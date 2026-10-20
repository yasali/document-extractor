"""Standalone, explicitly provisioned Paddle CPU OCR and owned compatibility probe.

No provider import at module load, installation, download, automatic fallback or pipeline wiring.
Raw polygons refer to the input bitmap. Separate aligned records retain complete geometry.
"""

import argparse
import base64
import fcntl
import hashlib
import importlib
import io
import json
import math
import os
import platform
import resource
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from types import FrameType
from typing import Annotated, Any, Final, Literal, TypedDict
from uuid import UUID, uuid4

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import Field

from extraction_workbench.config import (
    DeclaredOCR,
    LocalAsset,
    ProcessingProfile,
    UnprovisionedOCR,
    load_profile,
)
from extraction_workbench.contracts import (
    AffineTransform,
    CanonicalBox,
    FiniteNumber,
    NonnegativeInt,
    PageGeometry,
    Point,
    Sha256,
    StrictRecord,
)
from extraction_workbench.evidence import (
    apply_transform,
    canonical_box,
    compose_transforms,
    exif_pixel_transform,
    inverse_transform,
)

VERSIONS = {"paddleocr": "3.4.0", "paddlepaddle": "3.3.1", "paddlex": "3.4.3"}
MODELS = {"det": "PP-OCRv5_mobile_det", "rec": "en_PP-OCRv5_mobile_rec"}
ADAPTER_VERSION: Final = "extract-paddle-raw-v1"
MAX_ASSET_BYTES = 500_000_000
MAX_ASSET_FILES = 256
REQUIRED_FILES = {"inference.json", "inference.pdiparams", "inference.yml"}
ROOT = Path(__file__).resolve().parents[3]
Polygon = tuple[Point, Point, Point, Point]


class ProbeReceipt(StrictRecord):
    pid: int
    returncode: int | None
    elapsed_seconds: FiniteNumber
    output_bytes: NonnegativeInt
    terminated: bool
    reaped: bool


class OCRError(ValueError):
    def __init__(
        self, code: str, *, receipt: ProbeReceipt | None = None, diagnostic_type: str | None = None
    ) -> None:
        self.code, self.receipt, self.diagnostic_type = code, receipt, diagnostic_type
        super().__init__(code)


class OCRRegion(StrictRecord):
    detector_index: NonnegativeInt
    polygon: Polygon
    text: str | None
    score: Annotated[FiniteNumber, Field(ge=0, le=1)] | None
    recognition_order: NonnegativeInt | None


class OCRCapture(StrictRecord):
    capture_id: UUID
    adapter_version: Literal["extract-paddle-raw-v1"]
    bitmap_sha256: Sha256
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    coordinate_frame: Literal["input-bitmap-pixels"]
    detector_polygons: tuple[Polygon, ...]
    regions: tuple[OCRRegion, ...]
    identities: dict[str, str]
    canonical_alignment_verified: Literal[False]
    proposal_only: Literal[True]


class ProbeRequest(StrictRecord):
    bitmap_base64: str
    profile: ProcessingProfile


class ProbeReply(StrictRecord):
    kind: Literal["capture", "error"]
    capture: OCRCapture | None
    error_code: str | None
    diagnostic_type: str | None = None


@dataclass(frozen=True)
class VerifiedAssets:
    det: Path
    rec: Path
    assets: tuple[LocalAsset, ...]
    total_bytes: int
    manifest_sha256: str


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def encoded(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def plain(path: Path) -> Path:
    path = path.absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise OCRError("ocr_unsafe_path")
    return path


def regular_bytes(path: Path, maximum: int) -> bytes:
    path = plain(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OCRError("ocr_invalid_asset")
        payload = stream.read(maximum + 1)
    if len(payload) > maximum:
        raise OCRError("ocr_asset_limit_exceeded")
    return payload


def directory_files(root: Path) -> tuple[Path, ...]:
    root = plain(root)
    if not root.is_dir():
        raise OCRError("ocr_missing_assets")
    found = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in (*dirs, *files):
            plain(Path(directory) / name)
        for name in files:
            found.append(Path(directory) / name)
            if len(found) > MAX_ASSET_FILES:
                raise OCRError("ocr_asset_limit_exceeded")
    return tuple(sorted(found))


def verify_assets(settings: UnprovisionedOCR | DeclaredOCR) -> VerifiedAssets:
    if settings.engine != "paddleocr":
        raise OCRError("ocr_engine_not_selected")
    if not isinstance(settings, DeclaredOCR):
        raise OCRError("ocr_unprovisioned")
    if settings.runtime_version != VERSIONS["paddlepaddle"]:
        raise OCRError("ocr_version_mismatch")
    if len(settings.assets) > MAX_ASSET_FILES:
        raise OCRError("ocr_asset_limit_exceeded")
    try:
        grouped: dict[str, dict[str, LocalAsset]] = {"det": {}, "rec": {}}
        roots: dict[str, Path] = {}
        total = 0
        for asset in settings.assets:
            component, separator, relative = asset.name.partition("/")
            if (
                component not in grouped
                or not separator
                or not relative
                or (Path(relative).is_absolute() or ".." in Path(relative).parts)
            ):
                raise OCRError("ocr_invalid_asset")
            path = plain(Path(asset.path))
            root = path
            for _ in Path(relative).parts:
                root = root.parent
            if component in roots and roots[component] != root:
                raise OCRError("ocr_invalid_asset")
            roots[component] = root
            payload = regular_bytes(path, MAX_ASSET_BYTES - total)
            total += len(payload)
            if not payload or sha256(payload) != asset.sha256:
                raise OCRError("ocr_asset_hash_mismatch")
            grouped[component][relative] = asset
        if len(roots) != 2 or roots["det"] == roots["rec"]:
            raise OCRError("ocr_missing_assets")
        for component, entries in grouped.items():
            if not REQUIRED_FILES <= set(entries):
                raise OCRError("ocr_missing_assets")
            actual = {
                str(p.relative_to(roots[component])) for p in directory_files(roots[component])
            }
            if actual != set(entries):
                raise OCRError("ocr_asset_inventory_mismatch")
        return VerifiedAssets(
            roots["det"],
            roots["rec"],
            settings.assets,
            total,
            sha256(encoded([a.model_dump(mode="json") for a in settings.assets])),
        )
    except OCRError:
        raise
    except OSError:
        raise OCRError("ocr_missing_assets") from None


def require_versions() -> dict[str, str]:
    try:
        actual = {name: metadata.version(name) for name in VERSIONS}
    except metadata.PackageNotFoundError:
        raise OCRError("ocr_unavailable") from None
    if actual != VERSIONS:
        raise OCRError("ocr_version_mismatch")
    return actual


def _toml(value: Any) -> str:
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and math.isfinite(value):
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(_toml(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(f"{json.dumps(k)}={_toml(v)}" for k, v in value.items()) + "}"
    raise OCRError("ocr_invalid_profile")


def profile_bytes(profile: ProcessingProfile) -> bytes:
    return (
        "\n".join(
            f"{key} = {_toml(value)}" for key, value in profile.model_dump(mode="json").items()
        )
        + "\n"
    ).encode()


def write_new(path: Path, payload: bytes) -> None:
    path = plain(path)
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o400)


def inventory(base: ProcessingProfile, det: Path, rec: Path, output: Path) -> ProcessingProfile:
    if base.mode != "rules" or base.model.provider != "disabled":
        raise OCRError("ocr_invalid_profile")
    assets = []
    total = 0
    for component, root in (("det", plain(det)), ("rec", plain(rec))):
        for path in directory_files(root):
            payload = regular_bytes(path, MAX_ASSET_BYTES - total)
            total += len(payload)
            assets.append(
                LocalAsset(
                    name=f"{component}/{path.relative_to(root)}",
                    path=str(path),
                    sha256=sha256(payload),
                )
            )
    settings = DeclaredOCR(
        state="declared",
        engine="paddleocr",
        language="en",
        device="cpu",
        nonlinear_unwarping=False,
        runtime_version=VERSIONS["paddlepaddle"],
        assets=tuple(assets),
    )
    verify_assets(settings)
    profile = ProcessingProfile.model_validate(
        {**base.model_dump(), "profile_id": "extract-paddle-v1", "ocr": settings}
    )
    write_new(output, profile_bytes(profile))
    return profile


class GuardAudit(TypedDict):
    attempts: int
    spawn_attempts: int
    spawn_diagnostic: str | None


def _spawn_source(api: str) -> str:
    """Name a known library source location; never retain argv, paths or frame locals."""
    roots = {
        "paddle",
        "paddleocr",
        "paddlex",
        "cpuinfo",
        "platform",
        "numpy",
        "psutil",
        "modelscope",
        "huggingface_hub",
        "aistudio_sdk",
    }
    frame: FrameType | None = sys._getframe(1)
    try:
        for _ in range(32):
            if frame is None:
                break
            module = frame.f_globals.get("__name__")
            if (
                isinstance(module, str)
                and module.split(".")[0] in roots
                and all(part.isascii() and part.isidentifier() for part in module.split("."))
            ):
                return f"spawn:{api}:{module[:40]}:{frame.f_lineno}"[:64]
            frame = frame.f_back
        return f"spawn:{api}:other"
    finally:
        del frame


@contextmanager
def network_guard() -> Iterator[GuardAudit]:
    """Python socket guard, used only in the isolated child; not an OS isolation claim."""
    audit: GuardAudit = {"attempts": 0, "spawn_attempts": 0, "spawn_diagnostic": None}
    targets = (
        (socket, "create_connection"),
        (socket, "getaddrinfo"),
        (socket.socket, "connect"),
        (socket.socket, "connect_ex"),
        (socket.socket, "sendto"),
    )
    originals = [(owner, name, getattr(owner, name)) for owner, name in targets]
    spawning = [(subprocess, "Popen", subprocess.Popen), (os, "system", os.system)]
    if hasattr(os, "posix_spawn"):
        spawning.append((os, "posix_spawn", os.posix_spawn))

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        audit["attempts"] += 1
        raise OCRError("ocr_network_forbidden")

    def spawn_blocker(api: str) -> Callable[..., Any]:
        def forbidden_spawn(*args: Any, **kwargs: Any) -> Any:
            audit["spawn_attempts"] += 1
            diagnostic = _spawn_source(api)
            if audit["spawn_diagnostic"] is None:
                audit["spawn_diagnostic"] = diagnostic
            raise OCRError("ocr_runtime_spawn_forbidden", diagnostic_type=diagnostic)

        return forbidden_spawn

    try:
        for owner, name, _ in originals:
            setattr(owner, name, forbidden)
        for owner, name, _ in spawning:
            setattr(owner, name, spawn_blocker(name))
        yield audit
    finally:
        for owner, name, original in (*originals, *spawning):
            setattr(owner, name, original)


@contextmanager
def paddle_arm64_avx() -> Iterator[None]:
    """Answer the pinned core's x86 AVX queries from native ARM64 architecture, without IO."""
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        yield
        return

    original_pipe, original_spawn = os.popen, subprocess.Popen

    def core_caller() -> bool:
        frame = sys._getframe(2)
        try:
            return frame.f_globals.get("__name__") == "paddle.base.core"
        finally:
            del frame

    @dataclass(frozen=True)
    class AbsentAVXQuery:
        # This is an in-process query result, not an OS process or worker receipt.
        returncode: int = 1

        def communicate(self) -> tuple[bytes, bytes]:
            return b"", b""

    def local_pipe(*args: Any, **kwargs: Any) -> Any:
        if (
            len(args) == 1
            and args[0] == "sysctl machdep.cpu.features | grep -i avx"
            and not kwargs
            and core_caller()
        ):
            return io.StringIO("")
        return original_pipe(*args, **kwargs)

    def local_spawn(*args: Any, **kwargs: Any) -> Any:
        if (
            len(args) == 1
            and args[0] == "sysctl machdep.cpu.leaf7_features | grep -i avx"
            and kwargs.keys() == {"shell", "stdout", "stderr"}
            and kwargs["shell"] is True
            and kwargs["stdout"] == subprocess.PIPE
            and kwargs["stderr"] == subprocess.PIPE
            and core_caller()
        ):
            return AbsentAVXQuery()
        return original_spawn(*args, **kwargs)

    try:
        for owner, name, replacement in (
            (os, "popen", local_pipe),
            (subprocess, "Popen", local_spawn),
        ):
            setattr(owner, name, replacement)
        yield
    finally:
        for owner, name, original in (
            (os, "popen", original_pipe),
            (subprocess, "Popen", original_spawn),
        ):
            setattr(owner, name, original)


@contextmanager
def paddle_import_tools() -> Iterator[None]:
    """Resolve the pinned SDK's optional startup tool queries without executing a helper."""
    original = subprocess.check_output

    def local_query(*popenargs: Any, **kwargs: Any) -> Any:
        command = popenargs[0] if len(popenargs) == 1 else None
        # Paddle 3.3.1 calls these at import even for CPU inference. All other requests
        # still reach the outer spawn guard. No compiler or ccache is ever executed.
        if (
            isinstance(command, list)
            and len(command) == 2
            and all(isinstance(part, str) for part in command)
            and command[0] == "which"
            and command[1] in {"nvcc", "ccache"}
            and not (kwargs.keys() - {"stderr"})
        ):
            path = shutil.which(command[1])
            if path is None:
                raise subprocess.CalledProcessError(1, command)
            return os.fsencode(path) + b"\n"
        return original(*popenargs, **kwargs)

    subprocess.check_output = local_query
    try:
        with paddle_arm64_avx():
            yield
    finally:
        subprocess.check_output = original


def bitmap_info(payload: bytes, profile: ProcessingProfile) -> tuple[int, int]:
    try:
        if len(payload) > 8 * profile.limits.max_page_pixels + 65536:
            raise OCRError("ocr_bitmap_limit_exceeded")
        with Image.open(io.BytesIO(payload)) as image:
            width, height = image.size
            if image.format != "PNG" or image.mode != "RGB" or getattr(image, "n_frames", 1) != 1:
                raise OCRError("ocr_invalid_bitmap")
            if width * height > profile.limits.max_page_pixels or (
                max(width, height) > profile.limits.max_pixel_side
            ):
                raise OCRError("ocr_bitmap_limit_exceeded")
            image.verify()
        return width, height
    except OCRError:
        raise
    except Exception:
        raise OCRError("ocr_invalid_bitmap") from None


def _list(value: Any) -> list[Any]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if not isinstance(value, (list, tuple)):
        raise OCRError("ocr_invalid_response")
    return list(value)


def _number(value: Any) -> float:
    # The SDK can put NumPy scalar objects inside ordinary Python lists.
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise OCRError("ocr_invalid_response")
    return float(value)


def _polygon(value: Any, width: int, height: int) -> Polygon:
    points = _list(value)
    if len(points) != 4:
        raise OCRError("ocr_invalid_geometry")
    coordinates = []
    for pair in points:
        pair = _list(pair)
        if len(pair) != 2:
            raise OCRError("ocr_invalid_geometry")
        x, y = (_number(v) for v in pair)
        if not (0 <= x <= width and 0 <= y <= height):
            raise OCRError("ocr_invalid_geometry")
        coordinates.append(Point(x=float(x), y=float(y)))
    area = sum(
        a.x * b.y - b.x * a.y
        for a, b in zip(coordinates, coordinates[1:] + coordinates[:1], strict=True)
    )
    if abs(area) <= 0:
        raise OCRError("ocr_invalid_geometry")
    return (coordinates[0], coordinates[1], coordinates[2], coordinates[3])


def parse_result(
    raw: Any, bitmap: bytes, profile: ProcessingProfile, identities: dict[str, str]
) -> OCRCapture:
    try:
        width, height = bitmap_info(bitmap, profile)
        if not isinstance(raw, Mapping):
            raise OCRError("ocr_invalid_response")
        settings = raw["model_settings"]
        if (
            settings["use_doc_preprocessor"] is not False
            or settings["use_textline_orientation"] is not False
        ):
            raise OCRError("ocr_unrecorded_transform")
        detector = _list(raw["dt_polys"])
        texts, scores, polys = (
            _list(raw[name]) for name in ("rec_texts", "rec_scores", "rec_polys")
        )
        if (
            len(detector) > profile.limits.max_page_regions
            or len(texts) > profile.limits.max_page_regions
        ):
            raise OCRError("ocr_observation_limit_exceeded")
        if not len(texts) == len(scores) == len(polys) or any(
            not isinstance(t, str) for t in texts
        ):
            raise OCRError("ocr_invalid_response")
        if sum(len(t) for t in texts) > profile.limits.max_page_characters:
            raise OCRError("ocr_observation_limit_exceeded")
        polygons = tuple(_polygon(poly, width, height) for poly in detector)
        positions: dict[tuple[tuple[float, float], ...], deque[int]] = defaultdict(deque)
        for index, poly in enumerate(polygons):
            positions[tuple((p.x, p.y) for p in poly)].append(index)
        matched = {}
        for order, (text, score, poly) in enumerate(zip(texts, scores, polys, strict=True)):
            polygon = _polygon(poly, width, height)
            key = tuple((p.x, p.y) for p in polygon)
            score = _number(score)
            if not positions[key] or not 0 <= score <= 1:
                raise OCRError("ocr_invalid_response")
            matched[positions[key].popleft()] = (text, float(score), order)
        regions = tuple(
            OCRRegion(
                detector_index=i,
                polygon=poly,
                text=matched[i][0] if i in matched else None,
                score=matched[i][1] if i in matched else None,
                recognition_order=matched[i][2] if i in matched else None,
            )
            for i, poly in enumerate(polygons)
        )
        return OCRCapture(
            capture_id=uuid4(),
            adapter_version=ADAPTER_VERSION,
            bitmap_sha256=sha256(bitmap),
            width=width,
            height=height,
            coordinate_frame="input-bitmap-pixels",
            detector_polygons=polygons,
            regions=regions,
            identities=identities,
            canonical_alignment_verified=False,
            proposal_only=True,
        )
    except OCRError:
        raise
    except (KeyError, TypeError, ValueError):
        raise OCRError("ocr_invalid_response") from None


def _infer(bitmap: bytes, profile: ProcessingProfile) -> OCRCapture:
    assets = verify_assets(profile.ocr)
    versions = require_versions()
    if (
        platform.system() != "Darwin"
        or platform.machine() != "arm64"
        or sys.version_info[:2] != (3, 12)
    ):
        raise OCRError("ocr_platform_incompatible")
    bitmap_info(bitmap, profile)
    with network_guard() as audit:
        # All optional/provider imports happen after absence, asset and version checks.
        numpy = importlib.import_module("numpy")
        yaml = importlib.import_module("yaml")
        for component, root in (("det", assets.det), ("rec", assets.rec)):
            config = yaml.safe_load(regular_bytes(root / "inference.yml", MAX_ASSET_BYTES))
            if config["Global"]["model_name"] != MODELS[component]:
                raise OCRError("ocr_model_mismatch")
        with paddle_import_tools():
            # PaddleX can defer this import until construction, after startup handling ends.
            importlib.import_module("paddle")
            library = importlib.import_module("paddleocr")
            models = importlib.import_module("paddlex.inference.utils.official_models")
        manager = type(models.official_models)
        original = manager._get_model_local_path

        def no_model_lookup(*args: Any, **kwargs: Any) -> Any:
            raise OCRError("ocr_implicit_model_forbidden")

        manager._get_model_local_path = no_model_lookup
        provider = None
        try:
            provider = library.PaddleOCR(
                text_detection_model_name=MODELS["det"],
                text_detection_model_dir=str(assets.det),
                text_recognition_model_name=MODELS["rec"],
                text_recognition_model_dir=str(assets.rec),
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                text_rec_score_thresh=0.0,
                device="cpu",
                enable_hpi=False,
                enable_mkldnn=False,
                cpu_threads=2,
                text_recognition_batch_size=1,
            )
            with Image.open(io.BytesIO(bitmap)) as image:
                # PaddleX consumes BGR, matching its OpenCV image reader.
                pixels = numpy.array(image)[:, :, ::-1].copy()
            results = iter(provider.predict_iter(pixels))
            first = next(results, None)
            if first is None or next(results, None) is not None:
                raise OCRError("ocr_invalid_response")
            identities = {
                **versions,
                "adapter": ADAPTER_VERSION,
                "architecture_policy": "native-arm64-no-x86-avx-v1",
                "assets": assets.manifest_sha256,
                "det_model": MODELS["det"],
                "rec_model": MODELS["rec"],
                "python": platform.python_version(),
            }
            capture = parse_result(first, bitmap, profile, identities)
        finally:
            try:
                if provider is not None:
                    provider.close()
            finally:
                manager._get_model_local_path = original
        if audit["attempts"]:
            raise OCRError("ocr_network_forbidden")
        if audit["spawn_attempts"]:
            raise OCRError("ocr_runtime_spawn_forbidden", diagnostic_type=audit["spawn_diagnostic"])
        if verify_assets(profile.ocr) != assets:
            raise OCRError("ocr_assets_changed")
        return capture


def _require_ocr_lock(descriptor: int) -> None:
    """Reassert a trusted inherited open-file owner; never unlock or close its descriptor."""
    try:
        if type(descriptor) is not int or descriptor < 3:
            raise OCRError("ocr_invalid_lock")
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise OCRError("ocr_invalid_lock")
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OCRError:
        raise
    except OSError:
        raise OCRError("ocr_invalid_lock") from None


class OCRProbe:
    """Owns only its new process group; actual provider startup/inference shares one deadline."""

    def _command(self, arguments: tuple[str, ...]) -> tuple[str, ...]:
        return (sys.executable, "-m", "extraction_workbench.adapters.ocr", "_worker", *arguments)

    def run(
        self,
        bitmap: bytes,
        profile: ProcessingProfile,
        *,
        cancelled: threading.Event | None = None,
        deadline: float | None = None,
        lock_fd: int | None = None,
    ) -> tuple[OCRCapture, ProbeReceipt]:
        origin = time.monotonic()
        if lock_fd is not None:
            _require_ocr_lock(lock_fd)
        try:
            profile = ProcessingProfile.model_validate(profile)
        except ValueError:
            raise OCRError("ocr_invalid_profile") from None
        budget = profile.limits.page_deadline_seconds
        if not math.isfinite(budget) or budget <= 0:
            raise OCRError("ocr_invalid_budget")
        if deadline is not None and (
            isinstance(deadline, bool)
            or not isinstance(deadline, (int, float))
            or not math.isfinite(deadline)
        ):
            raise OCRError("ocr_invalid_budget")
        deadline = min(origin + budget, deadline) if deadline is not None else origin + budget
        if time.monotonic() >= deadline:
            raise OCRError("ocr_timeout")
        if cancelled is not None and cancelled.is_set():
            raise OCRError("ocr_cancelled")
        maximum = profile.limits.provider_response_bytes
        input_maximum = 12 * profile.limits.max_page_pixels + 1_000_000
        if len(bitmap) > 8 * profile.limits.max_page_pixels + 65536:
            raise OCRError("ocr_bitmap_limit_exceeded")
        request = ProbeRequest(bitmap_base64=base64.b64encode(bitmap).decode(), profile=profile)
        payload = request.model_dump_json().encode()
        if len(payload) > input_maximum:
            raise OCRError("ocr_request_limit_exceeded")
        if time.monotonic() >= deadline:
            raise OCRError("ocr_timeout")
        with (
            tempfile.TemporaryDirectory(prefix="extract-ocr-probe-") as cache,
            tempfile.TemporaryFile() as incoming,
            tempfile.TemporaryFile() as outgoing,
        ):
            incoming.write(payload)
            incoming.flush()
            incoming.seek(0)
            arguments = tuple(
                map(str, (incoming.fileno(), outgoing.fileno(), input_maximum, maximum))
            )
            descriptors: tuple[int, ...] = (incoming.fileno(), outgoing.fileno())
            if lock_fd is not None:
                arguments += (str(lock_fd),)
                descriptors += (lock_fd,)
            environment = {
                k: v
                for k, v in os.environ.items()
                if k.lower() not in {"http_proxy", "https_proxy", "all_proxy"}
            }
            environment.update(
                {
                    "PADDLE_PDX_CACHE_HOME": cache,
                    "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
                    "HF_HUB_OFFLINE": "1",
                    "HF_HUB_DISABLE_TELEMETRY": "1",
                }
            )
            _check_budget(deadline, cancelled)
            try:
                process = subprocess.Popen(
                    self._command(arguments),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                    pass_fds=descriptors,
                    start_new_session=True,
                    env=environment,
                )
            except OSError:
                raise OCRError("ocr_worker_start_failed") from None
            reason = None
            terminated = False
            try:
                while process.poll() is None:
                    if cancelled is not None and cancelled.is_set():
                        reason = "ocr_cancelled"
                        break
                    if os.fstat(outgoing.fileno()).st_size > maximum:
                        reason = "ocr_response_limit_exceeded"
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        reason = "ocr_timeout"
                        break
                    try:
                        process.wait(timeout=min(remaining, 0.05))
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if process.poll() is None:
                    terminated = True
                # Clean owned helpers as well as the leader, including on abnormal early exit.
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    reason = "ocr_cleanup_failed"
                try:
                    process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        reason = "ocr_cleanup_failed"
                    try:
                        process.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        reason = "ocr_cleanup_failed"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    reason = "ocr_cleanup_failed"
            count = os.fstat(outgoing.fileno()).st_size
            receipt = ProbeReceipt(
                pid=process.pid,
                returncode=process.poll(),
                elapsed_seconds=time.monotonic() - origin,
                output_bytes=count,
                terminated=terminated,
                reaped=process.returncode is not None,
            )
            if count > maximum:
                reason = "ocr_response_limit_exceeded"
            if reason:
                raise OCRError(reason, receipt=receipt)
            if process.returncode != 0:
                raise OCRError("ocr_worker_failed", receipt=receipt)
            outgoing.seek(0)
            try:
                reply = ProbeReply.model_validate_json(outgoing.read(maximum + 1))
            except ValueError:
                raise OCRError("ocr_invalid_response", receipt=receipt) from None
            if time.monotonic() >= deadline:
                raise OCRError("ocr_timeout", receipt=receipt)
            if reply.kind == "error" and reply.capture is None and reply.error_code:
                raise OCRError(
                    reply.error_code, receipt=receipt, diagnostic_type=reply.diagnostic_type
                )
            if reply.kind != "capture" or reply.capture is None or reply.error_code is not None:
                raise OCRError("ocr_invalid_response", receipt=receipt)
            if reply.capture.bitmap_sha256 != sha256(bitmap):
                raise OCRError("ocr_bitmap_identity_mismatch", receipt=receipt)
            return reply.capture, receipt


class OCRInput(StrictRecord):
    """Trusted host join. Encoded source pixels and rendered pixels are distinct states."""

    source_sha256: Sha256
    page_number: int = Field(gt=0)
    input_sha256: Sha256
    state: Literal["encoded_source", "rendered_bitmap"]
    geometry: PageGeometry


class GeometryStep(StrictRecord):
    from_frame: str
    to_frame: str
    transform: AffineTransform


class OCRGeometry(StrictRecord):
    version: Literal["extract-ocr-geometry-v1"]
    input: OCRInput
    exif_applied: int | None
    crop: tuple[int, int, int, int]
    scaled_size: tuple[int, int]
    rotation: int
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    bitmap_sha256: Sha256
    steps: tuple[GeometryStep, ...]
    source_to_ocr: AffineTransform
    ocr_to_source: AffineTransform
    ocr_to_display: AffineTransform


@dataclass(frozen=True)
class PreparedOCR:
    bitmap: bytes
    geometry: OCRGeometry


class AlignedRegion(StrictRecord):
    detector_index: NonnegativeInt
    source_polygon: Polygon
    display_polygon: Polygon
    canonical_bbox: CanonicalBox


class AlignedCapture(StrictRecord):
    """Separate geometric derivation, not semantic correctness or visual certification."""

    geometry: OCRGeometry
    raw: OCRCapture
    regions: tuple[AlignedRegion, ...]
    visual_alignment: Literal["unreviewed"]
    proposal_only: Literal[True]


def _affine(
    a: float = 1.0, b: float = 0.0, c: float = 0.0, d: float = 1.0, e: float = 0.0, f: float = 0.0
) -> AffineTransform:
    return AffineTransform(a=a, b=b, c=c, d=d, e=e, f=f)


def _png(image: Image.Image) -> bytes:
    # Build a fresh image: do not carry original EXIF/ICC/text into an OCR bitmap.
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    stream = io.BytesIO()
    clean.save(stream, format="PNG")
    return stream.getvalue()


def _check_budget(deadline: float, cancelled: threading.Event | None) -> None:
    if cancelled is not None and cancelled.is_set():
        raise OCRError("ocr_cancelled")
    if time.monotonic() >= deadline:
        raise OCRError("ocr_timeout")


def prepare_ocr(
    payload: bytes,
    binding: OCRInput,
    profile: ProcessingProfile,
    *,
    rotation: int,
    crop: tuple[int, int, int, int] | None = None,
    size: tuple[int, int] | None = None,
) -> PreparedOCR:
    """EXIF exactly once, then explicit crop, resize and clockwise cardinal rotation.

    Crop coordinates are in the normalized/rendered input frame, before scaling.
    The caller's trial controller accounts for this bounded synchronous preparation.
    """
    try:
        binding = OCRInput.model_validate(binding)
        profile = ProcessingProfile.model_validate(profile)
        if type(rotation) is not int or rotation not in (0, 90, 180, 270):
            raise OCRError("ocr_invalid_rotation")
        maximum = (
            profile.limits.max_upload_bytes
            if binding.state == "encoded_source"
            else 8 * profile.limits.max_page_pixels + 65536
        )
        if len(payload) > maximum:
            raise OCRError("ocr_bitmap_limit_exceeded")
        if sha256(payload) != binding.input_sha256:
            raise OCRError("ocr_bitmap_identity_mismatch")
        geometry = binding.geometry
        # Validate the entire declared display extent even when OCR detects no regions.
        x0g, y0g, x1g, y1g = geometry.crop_box or (
            0.0,
            0.0,
            geometry.source_width,
            geometry.source_height,
        )
        canonical_box(
            (Point(x=x0g, y=y0g), Point(x=x1g, y=y0g), Point(x=x1g, y=y1g), Point(x=x0g, y=y1g)),
            geometry,
        )
        exif = None
        with Image.open(io.BytesIO(payload)) as source:
            profile.limits.require_render_fit(width=source.width, height=source.height)
            if getattr(source, "n_frames", 1) != 1:
                raise OCRError("ocr_invalid_bitmap")
            if binding.state == "encoded_source":
                if source.format not in ("PNG", "JPEG"):
                    raise OCRError("ocr_invalid_bitmap")
                if (
                    geometry.source_frame != "image_top_left_pixels"
                    or geometry.crop_box is not None
                    or (geometry.source_width, geometry.source_height) != source.size
                    or binding.source_sha256 != binding.input_sha256
                ):
                    raise OCRError("ocr_source_geometry_mismatch")
                exif = source.getexif().get(274, 1)
                source_to_input, width, height = exif_pixel_transform(
                    source.width, source.height, exif
                )
                expected = compose_transforms((source_to_input, _affine(a=1 / width, d=1 / height)))
                # Geometry comes from the host display; compare all coefficients, not dimensions.
                if any(
                    not math.isclose(
                        getattr(expected, k),
                        getattr(geometry.source_to_canonical, k),
                        rel_tol=1e-12,
                        abs_tol=1e-12,
                    )
                    for k in "abcdef"
                ):
                    raise OCRError("ocr_source_geometry_mismatch")
                with ImageOps.exif_transpose(source) as normalized:
                    # Match the displayed white page rather than expose hidden RGB under alpha.
                    if normalized.mode in ("RGBA", "LA") or "transparency" in normalized.info:
                        with normalized.convert("RGBA") as rgba:
                            image = Image.new("RGB", rgba.size, "white")
                            image.paste(rgba, mask=rgba.getchannel("A"))
                    else:
                        image = normalized.convert("RGB")
            else:
                if source.format != "PNG" or source.mode != "RGB":
                    raise OCRError("ocr_invalid_bitmap")
                image = source.copy()  # Pixels already normalized by the trusted renderer.
                width, height = image.size
                source_to_input = compose_transforms(
                    (geometry.source_to_canonical, _affine(a=float(width), d=float(height)))
                )
        if (width, height) != (geometry.bitmap_width, geometry.bitmap_height):
            raise OCRError("ocr_source_geometry_mismatch")
        crop = (0, 0, width, height) if crop is None else crop
        if not isinstance(crop, tuple) or len(crop) != 4 or any(type(v) is not int for v in crop):
            raise OCRError("ocr_invalid_geometry")
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise OCRError("ocr_invalid_geometry")
        size = (x1 - x0, y1 - y0) if size is None else size
        if not isinstance(size, tuple) or len(size) != 2 or any(type(v) is not int for v in size):
            raise OCRError("ocr_invalid_geometry")
        profile.limits.require_render_fit(width=size[0], height=size[1])
        image = image.crop(crop).resize(size, Image.Resampling.LANCZOS)
        turn, out_width, out_height = exif_pixel_transform(
            *size, {0: 1, 90: 6, 180: 3, 270: 8}[rotation]
        )
        if rotation:
            image = image.transpose(
                {
                    90: Image.Transpose.ROTATE_270,
                    180: Image.Transpose.ROTATE_180,
                    270: Image.Transpose.ROTATE_90,
                }[rotation]
            )
        steps = (
            GeometryStep(from_frame="source", to_frame="input-pixels", transform=source_to_input),
            GeometryStep(
                from_frame="input-pixels",
                to_frame="crop-pixels",
                transform=_affine(e=-float(x0), f=-float(y0)),
            ),
            GeometryStep(
                from_frame="crop-pixels",
                to_frame="scaled-pixels",
                transform=_affine(a=size[0] / (x1 - x0), d=size[1] / (y1 - y0)),
            ),
            GeometryStep(from_frame="scaled-pixels", to_frame="ocr-pixels", transform=turn),
        )
        forward = compose_transforms(tuple(s.transform for s in steps))
        inverse = inverse_transform(forward)
        bitmap = _png(image)
        bitmap_info(bitmap, profile)
        record = OCRGeometry(
            version="extract-ocr-geometry-v1",
            input=binding,
            exif_applied=exif,
            crop=crop,
            scaled_size=size,
            rotation=rotation,
            width=out_width,
            height=out_height,
            bitmap_sha256=sha256(bitmap),
            steps=steps,
            source_to_ocr=forward,
            ocr_to_source=inverse,
            ocr_to_display=compose_transforms((inverse, geometry.source_to_canonical)),
        )
        return PreparedOCR(bitmap, record)
    except OCRError:
        raise
    except Exception:
        raise OCRError("ocr_invalid_geometry") from None


def align_capture(
    prepared: PreparedOCR, capture: OCRCapture, profile: ProcessingProfile
) -> AlignedCapture:
    """Join raw bitmap identities and map every vertex; reject displacement, never clip."""
    try:
        record = OCRGeometry.model_validate(prepared.geometry)
        capture = OCRCapture.model_validate(capture)
        width, height = bitmap_info(prepared.bitmap, profile)
        if (
            record.bitmap_sha256 != sha256(prepared.bitmap)
            or capture.bitmap_sha256 != record.bitmap_sha256
            or (capture.width, capture.height) != (width, height)
            or (record.width, record.height) != (width, height)
        ):
            raise OCRError("ocr_bitmap_identity_mismatch")
        forward = compose_transforms(tuple(s.transform for s in record.steps))
        if forward != record.source_to_ocr or inverse_transform(forward) != record.ocr_to_source:
            raise OCRError("ocr_invalid_geometry")
        if (
            compose_transforms((record.ocr_to_source, record.input.geometry.source_to_canonical))
            != record.ocr_to_display
        ):
            raise OCRError("ocr_invalid_geometry")
        if (
            len(capture.regions) != len(capture.detector_polygons)
            or len(capture.regions) > profile.limits.max_page_regions
            or sum(len(r.text or "") for r in capture.regions) > profile.limits.max_page_characters
        ):
            raise OCRError("ocr_observation_limit_exceeded")
        aligned = []
        for index, region in enumerate(capture.regions):
            if region.detector_index != index or region.polygon != capture.detector_polygons[index]:
                raise OCRError("ocr_region_identity_mismatch")
            _polygon([(p.x, p.y) for p in region.polygon], width, height)
            source_points = tuple(apply_transform(record.ocr_to_source, p) for p in region.polygon)
            box = canonical_box(source_points, record.input.geometry)
            display = tuple(apply_transform(record.ocr_to_display, p) for p in region.polygon)
            for raw, point in zip(region.polygon, source_points, strict=True):
                restored = apply_transform(forward, point)
                if not (
                    math.isclose(raw.x, restored.x, rel_tol=1e-9, abs_tol=1e-9)
                    and math.isclose(raw.y, restored.y, rel_tol=1e-9, abs_tol=1e-9)
                ):
                    raise OCRError("ocr_invalid_geometry")
            aligned.append(
                AlignedRegion(
                    detector_index=index,
                    source_polygon=(
                        source_points[0],
                        source_points[1],
                        source_points[2],
                        source_points[3],
                    ),
                    display_polygon=(display[0], display[1], display[2], display[3]),
                    canonical_bbox=box,
                )
            )
        return AlignedCapture(
            geometry=record,
            raw=capture,
            regions=tuple(aligned),
            visual_alignment="unreviewed",
            proposal_only=True,
        )
    except OCRError:
        raise
    except (ValueError, TypeError, ArithmeticError):
        raise OCRError("ocr_invalid_geometry") from None


class OCRTrial(StrictRecord):
    rotation: int
    status: Literal["succeeded", "failed", "not_started"]
    geometry: OCRGeometry | None
    raw: OCRCapture | None
    aligned: AlignedCapture | None
    receipt: ProbeReceipt | None
    error_code: str | None
    diagnostic_type: str | None


class OCRTrials(StrictRecord):
    input: OCRInput
    configuration_sha256: Sha256
    deadline_monotonic: FiniteNumber
    elapsed_seconds: FiniteNumber
    status: Literal["complete", "incomplete"]
    trials: tuple[OCRTrial, ...]


def run_trials(
    payload: bytes,
    binding: OCRInput,
    profile: ProcessingProfile,
    *,
    rotations: tuple[int, ...],
    crop: tuple[int, int, int, int] | None = None,
    size: tuple[int, int] | None = None,
    deadline: float | None = None,
    cancelled: threading.Event | None = None,
    probe: OCRProbe | None = None,
    prepared_sink: Callable[[PreparedOCR], None] | None = None,
    lock_fd: int | None = None,
) -> OCRTrials:
    """Explicit trials, serial startup, one absolute budget; no best-orientation selection.

    Preparation is pixel-bounded; budget checks surround preparation and alignment;
    the owned SDK worker enforces the remaining deadline and retains cleanup receipts.
    Stop on a failure: remaining requested orientations are explicit not-started outcomes.
    """
    origin = time.monotonic()
    profile = ProcessingProfile.model_validate(profile)
    binding = OCRInput.model_validate(binding)
    if (
        not isinstance(rotations, tuple)
        or not rotations
        or len(rotations) > profile.limits.orientation_trials
        or any(type(r) is not int or r not in (0, 90, 180, 270) for r in rotations)
        or len(set(rotations)) != len(rotations)
    ):
        raise OCRError("ocr_invalid_trials")
    if deadline is not None and (
        isinstance(deadline, bool)
        or not isinstance(deadline, (int, float))
        or not math.isfinite(deadline)
    ):
        raise OCRError("ocr_invalid_budget")
    page_deadline = origin + min(60.0, profile.limits.page_deadline_seconds)
    deadline = min(page_deadline, deadline) if deadline is not None else page_deadline
    runner = probe if probe is not None else OCRProbe()
    outcomes = []
    stopped: str | None = None
    for rotation in rotations:
        prepared = None
        raw = None
        aligned = None
        receipt = None
        diagnostic = None
        error_code = stopped
        status: Literal["succeeded", "failed", "not_started"] = "not_started"
        if stopped is None:
            try:
                _check_budget(deadline, cancelled)
                prepared = prepare_ocr(
                    payload, binding, profile, rotation=rotation, crop=crop, size=size
                )
                if prepared_sink is not None:
                    prepared_sink(prepared)
                _check_budget(deadline, cancelled)
                raw, receipt = runner.run(
                    prepared.bitmap,
                    profile,
                    cancelled=cancelled,
                    deadline=deadline,
                    **({"lock_fd": lock_fd} if lock_fd is not None else {}),
                )
                _check_budget(deadline, cancelled)
                aligned = align_capture(prepared, raw, profile)
                _check_budget(deadline, cancelled)
                status = "succeeded"
            except OCRError as error:
                error_code, diagnostic = error.code, error.diagnostic_type
                receipt = error.receipt or receipt
                stopped = error_code
                status = "failed"
        outcomes.append(
            OCRTrial(
                rotation=rotation,
                status=status,
                geometry=prepared.geometry if prepared else None,
                raw=raw,
                aligned=aligned,
                receipt=receipt,
                error_code=error_code,
                diagnostic_type=diagnostic,
            )
        )
    return OCRTrials(
        input=binding,
        configuration_sha256=profile.configuration_sha256,
        deadline_monotonic=deadline,
        elapsed_seconds=time.monotonic() - origin,
        status="incomplete" if stopped else "complete",
        trials=tuple(outcomes),
    )


def select_trial(batch: OCRTrials, rotation: int) -> AlignedCapture:
    """Host choice is explicit, and an incomplete page cannot masquerade as completion."""
    batch = OCRTrials.model_validate(batch)
    if type(rotation) is int and batch.status == "complete":
        for trial in batch.trials:
            if (
                trial.rotation == rotation
                and trial.status == "succeeded"
                and trial.aligned is not None
            ):
                return trial.aligned
    raise OCRError("ocr_selection_unavailable")


def _worker(arguments: list[str]) -> int:
    try:
        incoming, outgoing, maximum_input, maximum_output = map(int, arguments[:4])
        if len(arguments) == 5:
            _require_ocr_lock(int(arguments[4]))
        elif len(arguments) != 4:
            raise OCRError("ocr_invalid_lock")
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        # Also constrains unexpected provider writes; a provider needing larger writes fails.
        resource.setrlimit(resource.RLIMIT_FSIZE, (maximum_output, maximum_output))
        with os.fdopen(incoming, "rb", closefd=False) as stream:
            payload = stream.read(maximum_input + 1)
        if len(payload) > maximum_input:
            raise OCRError("ocr_request_limit_exceeded")
        request = ProbeRequest.model_validate_json(payload)
        bitmap = base64.b64decode(request.bitmap_base64, validate=True)
        capture = _infer(bitmap, request.profile)
        reply = ProbeReply(kind="capture", capture=capture, error_code=None)
    except Exception as error:
        code = error.code if isinstance(error, OCRError) else "ocr_provider_failed"
        # Guard diagnostics contain only API and known library module/line, never argv/paths.
        diagnostic = error.diagnostic_type if isinstance(error, OCRError) else None
        reply = ProbeReply(
            kind="error",
            capture=None,
            error_code=code,
            diagnostic_type=(diagnostic or type(error).__name__)[:64],
        )
    try:
        result = reply.model_dump_json().encode()
        if len(result) > maximum_output:
            result = (
                ProbeReply(kind="error", capture=None, error_code="ocr_response_limit_exceeded")
                .model_dump_json()
                .encode()
            )
        with os.fdopen(outgoing, "wb", closefd=False) as stream:
            stream.write(result)
            stream.flush()
        return 0
    except Exception:
        return 1


def synthetic_bitmap() -> bytes:
    image = Image.new("RGB", (1200, 400), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    draw.text((60, 70), "INVOICE TEST 2048", font=font, fill="black")
    draw.text((60, 220), "TOTAL USD 123.45", font=font, fill="black")
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def compatibility_probe(profile: ProcessingProfile, output: Path) -> dict[str, Any]:
    output = plain(output)
    output.mkdir(mode=0o700)  # parent must exist; never reuse a prior or partial probe
    bitmap = synthetic_bitmap()
    write_new(output / "input.png", bitmap)
    write_new(output / "profile.toml", profile_bytes(profile))
    capture = None
    worker_receipt = None
    error_code = None
    diagnostic_type = None
    try:
        capture, worker_receipt = OCRProbe().run(bitmap, profile)
        write_new(output / "capture.json", capture.model_dump_json(indent=2).encode())
        with Image.open(io.BytesIO(bitmap)) as image:
            annotated = image.copy()
        draw = ImageDraw.Draw(annotated)
        for region in capture.regions:
            points = [(p.x, p.y) for p in region.polygon]
            draw.line(points + points[:1], fill="red", width=2)
        stream = io.BytesIO()
        annotated.save(stream, format="PNG")
        write_new(output / "raw-polygons.png", stream.getvalue())
        recognized = " ".join(
            " ".join((r.text or "").upper().split())
            for r in sorted(
                (r for r in capture.regions if r.recognition_order is not None),
                key=lambda r: r.recognition_order if r.recognition_order is not None else -1,
            )
        )
        text_check = all(
            expected in recognized for expected in ("INVOICE TEST 2048", "TOTAL USD 123.45")
        )
        if not text_check:
            error_code = "ocr_probe_text_mismatch"
    except OCRError as error:
        error_code, worker_receipt = error.code, error.receipt
        diagnostic_type = error.diagnostic_type
        text_check = False
    distributions: dict[str, str | None] = {}
    for name in (*VERSIONS, "numpy", "PyYAML"):
        try:
            distributions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            distributions[name] = None
    receipt = {
        "probe_id": str(uuid4()),
        "status": "passed" if error_code is None else "failed",
        "error_code": error_code,
        "diagnostic_type": diagnostic_type,
        "observed_distributions": distributions,
        "platform": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "provider_readiness": error_code is None,
        "scope": "independent straight English bitmap only",
        "text_check": text_check,
        "region_count": len(capture.regions) if capture else 0,
        "configuration_sha256": profile.configuration_sha256,
        "adapter_version": ADAPTER_VERSION,
        "identities": capture.identities if capture else {},
        "worker": worker_receipt.model_dump(mode="json") if worker_receipt else None,
        "canonical_alignment_verified": False,
        "proposal_only": True,
        "approval_available": False,
        "code_sha256": sha256(Path(__file__).read_bytes()),
        "lock_sha256": sha256((ROOT / "uv.lock").read_bytes()),
        "files": {p.name: sha256(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()},
        "network_enforcement": (
            "local paths; Python socket/spawn guards; "
            "pinned implicit-model lookup denied; not OS isolation"
        ),
    }
    write_new(output / "READY.json", encoded(receipt))
    return receipt


def _draw_polygons(bitmap: bytes, polygons: tuple[Polygon, ...]) -> bytes:
    with Image.open(io.BytesIO(bitmap)) as opened:
        image = opened.convert("RGB")
    draw = ImageDraw.Draw(image)
    for polygon in polygons:
        points = [(p.x, p.y) for p in polygon]
        draw.line(points + points[:1], fill="red", width=3)
    return _png(image)


def geometry_audit(profile: ProcessingProfile, output: Path) -> dict[str, Any]:
    """Learner-owned independent six-case run; synthetic known orientation is host input.

    Each case requests one explicitly known correction, never an automatic OCR winner.
    Real repeated-startup/deadline behavior is separately exercised by owned fake workers.
    No corpus, gold label or T020 artifact is read. A text check cannot approve geometry.
    """
    output = plain(output)
    output.mkdir(mode=0o700)
    write_new(output / "profile.toml", profile_bytes(profile))
    upright = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(upright)
    font = ImageFont.load_default(size=48)
    expected = ("GEOMETRY CASE 021", "TOTAL USD 246.80")
    draw.text((110, 120), expected[0], font=font, fill="black")
    draw.text((310, 360), expected[1], font=font, fill="black")
    cases = []
    gallery = []
    definitions = (
        ("cardinal-0", 0, 1, None),
        ("cardinal-90", 270, 1, Image.Transpose.ROTATE_270),
        ("cardinal-180", 180, 1, Image.Transpose.ROTATE_180),
        ("cardinal-270", 90, 1, Image.Transpose.ROTATE_90),
        ("exif-2", 0, 2, Image.Transpose.FLIP_LEFT_RIGHT),
        ("exif-7", 0, 7, Image.Transpose.TRANSVERSE),
    )
    for name, rotation, exif, operation in definitions:
        case_dir = output / name
        case_dir.mkdir(mode=0o700)
        image = upright.copy() if operation is None else upright.transpose(operation)
        stream = io.BytesIO()
        tag = Image.Exif()
        tag[274] = exif
        image.save(stream, format="PNG", exif=tag)
        source = stream.getvalue()
        write_new(case_dir / "source.png", source)
        # Independent display pixels use Pillow's EXIF implementation, not our matrix.
        with Image.open(io.BytesIO(source)) as opened:
            display = ImageOps.exif_transpose(opened).convert("RGB")
        display_bytes = _png(display)
        write_new(case_dir / "display.png", display_bytes)
        transform, _, _ = exif_pixel_transform(image.width, image.height, exif)
        geometry = PageGeometry(
            source_width=float(image.width),
            source_height=float(image.height),
            source_frame="image_top_left_pixels",
            crop_box=None,
            rotation=0,
            bitmap_width=display.width,
            bitmap_height=display.height,
            render_dpi=150,
            source_to_canonical=compose_transforms(
                (transform, _affine(a=1 / display.width, d=1 / display.height))
            ),
            preprocessing_transforms=(transform,),
            orientation_normalized=exif != 1,
        )
        binding = OCRInput(
            source_sha256=sha256(source),
            input_sha256=sha256(source),
            page_number=1,
            state="encoded_source",
            geometry=geometry,
        )

        def retain(prepared: PreparedOCR, destination: Path = case_dir) -> None:
            try:
                write_new(destination / "ocr-input.png", prepared.bitmap)
                write_new(
                    destination / "geometry.json",
                    prepared.geometry.model_dump_json(indent=2).encode(),
                )
            except OSError:
                raise OCRError("ocr_audit_write_failed") from None

        batch = run_trials(source, binding, profile, rotations=(rotation,), prepared_sink=retain)
        write_new(case_dir / "trials.json", batch.model_dump_json(indent=2).encode())
        trial = batch.trials[0]
        text_check = False
        if trial.raw is not None:
            actual_bitmap = regular_bytes(
                case_dir / "ocr-input.png", profile.limits.max_upload_bytes
            )
            write_new(
                case_dir / "raw-polygons.png",
                _draw_polygons(actual_bitmap, trial.raw.detector_polygons),
            )
            text = " ".join(
                " ".join((r.text or "").upper().split())
                for r in sorted(
                    (r for r in trial.raw.regions if r.recognition_order is not None),
                    key=lambda r: r.recognition_order if r.recognition_order is not None else -1,
                )
            )
            text_check = all(phrase in text for phrase in expected)
        if batch.status == "complete":
            selected = select_trial(batch, rotation)
            write_new(case_dir / "selected.json", selected.model_dump_json(indent=2).encode())
            write_new(
                case_dir / "source-overlay.png",
                _draw_polygons(_png(image), tuple(r.source_polygon for r in selected.regions)),
            )
            pixels = tuple(
                tuple(
                    apply_transform(_affine(a=float(display.width), d=float(display.height)), p)
                    for p in r.display_polygon
                )
                for r in selected.regions
            )
            quads = tuple((p[0], p[1], p[2], p[3]) for p in pixels)
            overlay = _draw_polygons(display_bytes, quads)
            with Image.open(io.BytesIO(overlay)) as opened:
                annotated = opened.copy()
            painter = ImageDraw.Draw(annotated)
            for region in selected.regions:
                box = region.canonical_bbox
                painter.rectangle(
                    (
                        box.x0 * display.width,
                        box.y0 * display.height,
                        box.x1 * display.width,
                        box.y1 * display.height,
                    ),
                    outline="blue",
                    width=2,
                )
            write_new(case_dir / "display-overlay.png", _png(annotated))
        passed = batch.status == "complete" and text_check
        cases.append(
            {
                "case": name,
                "status": "passed" if passed else "failed",
                "error_code": trial.error_code
                or (None if text_check else "ocr_audit_text_mismatch"),
                "requested_rotations": [rotation],
                "selected_rotation": rotation if batch.status == "complete" else None,
                "exif": exif,
                "source_sha256": binding.source_sha256,
                "page_number": 1,
                "text_check": text_check,
                "visual_review": "pending",
            }
        )
        # Names are fixed host constants; no document/provider text is interpolated as HTML.
        pictures = (
            ("source-overlay.png", "ocr-input.png", "raw-polygons.png", "display-overlay.png")
            if batch.status == "complete"
            else ("source.png", "display.png")
        )
        gallery.append(
            f"<section><h2>{name}: {'passed' if passed else 'failed'}</h2>"
            + "".join(
                f'<figure><figcaption>{picture}</figcaption><a href="{name}/{picture}">'
                f'<img src="{name}/{picture}" alt="{picture}"></a></figure>'
                for picture in pictures
            )
            + "</section>"
        )
    html = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        "<title>T021 geometry audit</title><style>body{font:16px system-ui;margin:2rem}"
        "section{border-top:1px solid #888}"
        "figure{display:inline-block;width:44%;vertical-align:top}"
        "img{max-width:100%;max-height:700px}</style>"
        "<h1>T021 geometry audit — visual review pending</h1>"
        "<p>Red: mapped polygons. Blue: canonical enclosing boxes. "
        "Compare source, OCR input, raw polygons and display overlay. "
        "Click an image for full size. Inspect every text edge for displacement, "
        "mirroring, crop or missing regions. "
        "Text and mathematical checks do not approve alignment.</p>" + "".join(gallery) + "</html>"
    )
    write_new(output / "index.html", html.encode())
    receipt = {
        "version": "extract-ocr-geometry-audit-v1",
        "audit_id": str(uuid4()),
        "status": "passed" if all(c["status"] == "passed" for c in cases) else "failed",
        "cases": cases,
        "visual_review": "pending",
        "proposal_only": True,
        "approval_available": False,
        "configuration_sha256": profile.configuration_sha256,
        "code_sha256": sha256(Path(__file__).read_bytes()),
        "evidence_code_sha256": sha256(
            (ROOT / "src/extraction_workbench/evidence.py").read_bytes()
        ),
        "lock_sha256": sha256((ROOT / "uv.lock").read_bytes()),
        "scope": (
            "six independent synthetic pages; explicit known single rotation per page; "
            "not corpus readiness"
        ),
        "files": {
            str(p.relative_to(output)): sha256(p.read_bytes())
            for p in sorted(output.rglob("*"))
            if p.is_file()
        },
    }
    write_new(output / "READY.json", encoded(receipt))
    return receipt


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "_worker":
        return _worker(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("inventory", "probe", "geometry-audit"):
        selected = commands.add_parser(name)
        selected.add_argument("--config", required=True, type=Path)
        selected.add_argument("--output", required=True, type=Path)
        if name == "inventory":
            selected.add_argument("--det-dir", required=True, type=Path)
            selected.add_argument("--rec-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        output = plain(args.output)
        if ROOT / "var" not in output.parents:
            raise OCRError("ocr_output_must_be_under_project_var")
        profile = load_profile(args.config)
        if args.command == "inventory":
            selected_profile = inventory(profile, args.det_dir, args.rec_dir, output)
            assert isinstance(selected_profile.ocr, DeclaredOCR)
            print(
                json.dumps(
                    {
                        "configuration_sha256": selected_profile.configuration_sha256,
                        "readiness": "unverified",
                        "assets": len(selected_profile.ocr.assets),
                    }
                )
            )
            return 0
        receipt = (
            geometry_audit(profile, output)
            if args.command == "geometry-audit"
            else compatibility_probe(profile, output)
        )
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "passed" else 1
    except Exception as error:
        code = error.code if isinstance(error, OCRError) else "ocr_operation_failed"
        print(json.dumps({"error_code": code, "provider_readiness": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
