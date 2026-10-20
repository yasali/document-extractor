"""Deterministic OCR boundary and owned-probe checks; no actual provider or model assets."""

import copy
import io
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from extraction_workbench.adapters import ocr
from extraction_workbench.config import DeclaredOCR, LocalAsset, load_profile

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def profile():
    return load_profile(ROOT / "configs/extract-rules.toml")


@pytest.fixture
def declared(tmp_path, profile):
    assets = []
    for component in ("det", "rec"):
        directory = tmp_path / component
        directory.mkdir()
        for name, payload in (
            ("inference.json", b'{"independent":"test graph"}'),
            ("inference.pdiparams", b"independent test weights"),
            ("inference.yml", f"Global:\n  model_name: {ocr.MODELS[component]}\n".encode()),
        ):
            target = directory / name
            target.write_bytes(payload)
            assets.append(
                LocalAsset(name=f"{component}/{name}", path=str(target), sha256=ocr.sha256(payload))
            )
    settings = DeclaredOCR(
        state="declared",
        engine="paddleocr",
        language="en",
        device="cpu",
        nonlinear_unwarping=False,
        runtime_version=ocr.VERSIONS["paddlepaddle"],
        assets=tuple(assets),
    )
    return profile.model_copy(update={"ocr": settings})


def bitmap():
    stream = io.BytesIO()
    Image.new("RGB", (100, 80), "white").save(stream, format="PNG")
    return stream.getvalue()


def response():
    return {
        "dt_polys": [[[2, 3], [70, 3], [70, 20], [2, 20]], [[2, 30], [70, 30], [70, 50], [2, 50]]],
        "rec_polys": [[[2, 3], [70, 3], [70, 20], [2, 20]]],
        "rec_texts": ["Printed 0.00"],
        "rec_scores": [0.01],
        "model_settings": {"use_doc_preprocessor": False, "use_textline_orientation": False},
    }


def test_capture_keeps_low_score_and_unrecognized_detector_region(profile):
    capture = ocr.parse_result(response(), bitmap(), profile, {"test": "simulated"})
    assert capture.width == 100 and capture.height == 80
    assert capture.bitmap_sha256 == ocr.sha256(bitmap())
    assert capture.regions[0].text == "Printed 0.00" and capture.regions[0].score == 0.01
    assert capture.regions[1].text is None and capture.regions[1].score is None
    assert len(capture.detector_polygons) == 2 and capture.coordinate_frame == "input-bitmap-pixels"
    assert capture.proposal_only and not capture.canonical_alignment_verified


@pytest.mark.parametrize(
    "fault",
    [
        "length",
        "outside",
        "nan",
        "score",
        "bool_score",
        "polygon",
        "no_detector",
        "transformed",
        "extra_page",
        "bool_coordinate",
    ],
)
def test_invalid_provider_results_are_rejected_without_truncation(profile, fault):
    result = response()
    if fault == "length":
        result["rec_scores"] = []
    elif fault == "outside":
        result["dt_polys"][0][0][0] = 101
    elif fault == "nan":
        result["dt_polys"][0][0][0] = float("nan")
    elif fault == "score":
        result["rec_scores"] = [1.1]
    elif fault == "bool_score":
        result["rec_scores"] = [True]
    elif fault == "polygon":
        result["dt_polys"][0] = [[0, 0]] * 4
    elif fault == "no_detector":
        result["dt_polys"] = []
    elif fault == "transformed":
        result["model_settings"]["use_doc_preprocessor"] = True
    elif fault == "extra_page":
        result = [result, copy.deepcopy(result)]
    elif fault == "bool_coordinate":
        result["dt_polys"][0][0][0] = True
    with pytest.raises(ocr.OCRError):
        ocr.parse_result(result, bitmap(), profile, {"test": "simulated"})


def test_empty_recognition_and_duplicate_regions_remain_distinct(profile):
    result = response()
    result["dt_polys"][1] = copy.deepcopy(result["dt_polys"][0])
    result["rec_polys"] *= 2
    result["rec_texts"] = ["", "same"]
    result["rec_scores"] = [0.0, 0.5]
    capture = ocr.parse_result(result, bitmap(), profile, {})
    assert [r.text for r in capture.regions] == ["", "same"]
    assert [r.detector_index for r in capture.regions] == [0, 1]


def test_limits_are_inclusive_and_do_not_drop_regions(profile):
    limits = profile.limits.model_copy(update={"max_page_regions": 2, "max_page_characters": 12})
    selected = profile.model_copy(update={"limits": limits})
    assert len(ocr.parse_result(response(), bitmap(), selected, {}).regions) == 2
    for key, value in (
        ("max_page_regions", 1),
        ("max_page_characters", 11),
        ("max_page_pixels", 7999),
    ):
        constrained = profile.model_copy(
            update={"limits": profile.limits.model_copy(update={key: value})}
        )
        with pytest.raises(ocr.OCRError):
            ocr.parse_result(response(), bitmap(), constrained, {})


def test_assets_are_complete_and_content_bound(declared):
    verified = ocr.verify_assets(declared.ocr)
    assert len(verified.assets) == 6 and verified.total_bytes > 0
    target = Path(declared.ocr.assets[0].path)
    target.write_bytes(b"changed")
    with pytest.raises(ocr.OCRError, match="ocr_asset_hash_mismatch"):
        ocr.verify_assets(declared.ocr)


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "unlisted",
        "symlink",
        "foreign_name",
        "wrong_runtime",
        "wrong_engine",
        "unprovisioned",
        "ceiling",
    ],
)
def test_missing_or_unsafe_assets_stop_before_provider_import(
    declared, profile, monkeypatch, fault
):
    settings = declared.ocr
    first = Path(settings.assets[0].path)
    if fault == "missing":
        first.unlink()
    elif fault == "unlisted":
        (first.parent / "unlisted.txt").write_bytes(b"unknown")
    elif fault == "symlink":
        elsewhere = first.parent / "elsewhere"
        first.rename(elsewhere)
        first.symlink_to(elsewhere)
    elif fault == "foreign_name":
        settings = settings.model_copy(
            update={
                "assets": (
                    settings.assets[0].model_copy(update={"name": "../inference.json"}),
                    *settings.assets[1:],
                )
            }
        )
    elif fault == "wrong_runtime":
        settings = settings.model_copy(update={"runtime_version": "future"})
    elif fault == "wrong_engine":
        settings = settings.model_copy(update={"engine": "tesseract"})
    elif fault == "unprovisioned":
        settings = profile.ocr
    elif fault == "ceiling":
        monkeypatch.setattr(ocr, "MAX_ASSET_BYTES", 1)
    with pytest.raises(ocr.OCRError):
        ocr.verify_assets(settings)
    assert "paddleocr" not in sys.modules


def test_inventory_creates_frozen_profile_without_dependency_or_model_acquisition(
    declared, tmp_path, profile
):
    output = tmp_path / "profile.toml"
    selected = ocr.inventory(
        profile,
        Path(declared.ocr.assets[0].path).parent,
        Path(declared.ocr.assets[-1].path).parent,
        output,
    )
    actual = load_profile(output)
    assert actual == selected and actual.ocr.state == "declared"
    assert actual.model.provider == "disabled" and profile.ocr.state == "unprovisioned"
    assert output.stat().st_mode & 0o777 == 0o400
    with pytest.raises(FileExistsError):
        ocr.inventory(
            profile,
            Path(declared.ocr.assets[0].path).parent,
            Path(declared.ocr.assets[-1].path).parent,
            output,
        )


def test_python_network_guard_rejects_requests_and_tracks_attempts():
    with ocr.network_guard() as audit:
        with pytest.raises(ocr.OCRError, match="ocr_network_forbidden"):
            socket.create_connection(("127.0.0.1", 9))
    assert audit["attempts"] == 1


@pytest.mark.parametrize("api", ["Popen", "system", "posix_spawn"])
def test_spawn_diagnostic_identifies_sdk_source_without_exposing_arguments(api):
    def perform():
        if api == "Popen":
            subprocess.Popen(["private-executable", "private-token"])
        else:
            getattr(os, api)("private-shell-or-path")

    namespace = {"__name__": "paddle.base.core", "perform": perform}
    exec(compile("def request():\n    perform()\n", "synthetic_sdk.py", "exec"), namespace)
    with ocr.network_guard() as audit:
        with pytest.raises(ocr.OCRError) as raised:
            namespace["request"]()
    diagnostic = f"spawn:{api}:paddle.base.core:2"
    assert raised.value.code == "ocr_runtime_spawn_forbidden"
    assert raised.value.diagnostic_type == audit["spawn_diagnostic"] == diagnostic
    assert "private" not in str(raised.value) + diagnostic
    assert audit["spawn_attempts"] == 1


@pytest.mark.parametrize("module", ["private.site", "paddle.private-secret", "paddle.\u03bb"])
def test_spawn_diagnostic_omits_unknown_or_non_identifier_source_labels(module):
    namespace = {"__name__": module, "subprocess": subprocess}
    exec(
        compile("def request():\n    subprocess.Popen(['secret'])\n", "private.py", "exec"),
        namespace,
    )
    with ocr.network_guard():
        with pytest.raises(ocr.OCRError) as raised:
            namespace["request"]()
    assert raised.value.diagnostic_type == "spawn:Popen:other"


@pytest.mark.parametrize("found", [None, "/independent-test/bin/tool"])
def test_paddle_import_tool_queries_do_not_spawn_and_restore_on_error(monkeypatch, found):
    original = subprocess.check_output
    monkeypatch.setattr(ocr.shutil, "which", lambda tool: found)
    with ocr.network_guard() as audit:
        with pytest.raises(ValueError, match="controlled import failure"):
            with ocr.paddle_import_tools():
                for tool in ("nvcc", "ccache"):
                    if found:
                        assert (
                            subprocess.check_output(["which", tool]) == os.fsencode(found) + b"\n"
                        )
                    else:
                        with pytest.raises(subprocess.CalledProcessError) as raised:
                            subprocess.check_output(["which", tool], stderr=subprocess.DEVNULL)
                        assert raised.value.returncode == 1
                raise ValueError("controlled import failure")
        assert subprocess.check_output is original
    assert audit["spawn_attempts"] == 0


@pytest.mark.parametrize(
    ("command", "options"),
    [
        (["which", "python"], {}),
        (["nvcc", "--version"], {}),
        (["which", "nvcc", "ccache"], {}),
        (["which", "ccache"], {"shell": True}),
        ("which ccache", {}),
    ],
)
def test_import_query_shim_does_not_allow_other_process_requests(command, options):
    with ocr.network_guard() as audit, ocr.paddle_import_tools():
        with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
            subprocess.check_output(command, **options)
    assert audit["spawn_attempts"] == 1


@pytest.fixture
def arm64_sdk(monkeypatch):
    monkeypatch.setattr(ocr.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(ocr.platform, "machine", lambda: "arm64")
    namespace = {"__name__": "paddle.base.core", "os": os, "subprocess": subprocess}
    exec(
        compile(
            "def pipe(command):\n    return os.popen(command)\n"
            "def spawn(command, **options):\n    return subprocess.Popen(command, **options)\n"
            "def has_avx():\n"
            "    stream = os.popen('sysctl machdep.cpu.features | grep -i avx')\n"
            "    first = stream.read()\n    stream.close()\n"
            "    query = subprocess.Popen('sysctl machdep.cpu.leaf7_features | grep -i avx', "
            "shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)\n"
            "    out, err = query.communicate()\n"
            "    return bool(first) or query.returncode == 0, out, err\n",
            "independent_sdk_queries.py",
            "exec",
        ),
        namespace,
    )
    return namespace


def test_arm64_avx_queries_are_architecture_derived_without_helpers_and_restore(arm64_sdk):
    original_pipe, original_spawn = os.popen, subprocess.Popen
    with ocr.network_guard() as audit:
        guarded_spawn = subprocess.Popen
        with pytest.raises(ValueError, match="controlled import failure"):
            with ocr.paddle_arm64_avx():
                assert arm64_sdk["has_avx"]() == (False, b"", b"")
                raise ValueError("controlled import failure")
        assert subprocess.Popen is guarded_spawn and os.popen is original_pipe
    assert subprocess.Popen is original_spawn
    assert audit["spawn_attempts"] == 0


@pytest.mark.parametrize(("system", "machine"), [("Darwin", "x86_64"), ("Linux", "arm64")])
def test_avx_answer_is_not_assumed_for_other_platforms(arm64_sdk, monkeypatch, system, machine):
    monkeypatch.setattr(ocr.platform, "system", lambda: system)
    monkeypatch.setattr(ocr.platform, "machine", lambda: machine)
    with ocr.network_guard() as audit, ocr.paddle_arm64_avx():
        with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
            arm64_sdk["has_avx"]()
    assert audit["spawn_attempts"] == 1


def test_avx_query_is_not_handled_outside_the_pinned_core_module(arm64_sdk):
    arm64_sdk["__name__"] = "paddle.unrelated"
    with ocr.network_guard() as audit, ocr.paddle_arm64_avx():
        with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
            arm64_sdk["has_avx"]()
    assert audit["spawn_attempts"] == 1


@pytest.mark.parametrize("change", ["shell", "extra_option", "different_command", "extra_command"])
def test_architecture_query_shim_keeps_changed_shell_requests_blocked(arm64_sdk, change):
    command = "sysctl machdep.cpu.leaf7_features | grep -i avx"
    options = {"shell": True, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if change == "shell":
        options["shell"] = False
    elif change == "extra_option":
        options["env"] = {}
    elif change == "different_command":
        command = "sysctl hw.memsize"
    else:
        command += "; echo private-text"
    with ocr.network_guard() as audit, ocr.paddle_arm64_avx():
        with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
            arm64_sdk["spawn"](command, **options)
    assert audit["spawn_attempts"] == 1


@pytest.mark.parametrize("changed", [None, "paddleocr", "paddlepaddle", "paddlex"])
def test_distribution_versions_are_explicit(monkeypatch, changed):
    monkeypatch.setattr(
        ocr.metadata, "version", lambda name: "unknown" if name == changed else ocr.VERSIONS[name]
    )
    if changed:
        with pytest.raises(ocr.OCRError, match="ocr_version_mismatch"):
            ocr.require_versions()
    else:
        assert ocr.require_versions() == ocr.VERSIONS


def test_provider_absence_is_an_error_not_a_skip(monkeypatch):
    def missing(name):
        raise ocr.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(ocr.metadata, "version", missing)
    with pytest.raises(ocr.OCRError, match="ocr_unavailable"):
        ocr.require_versions()


class ScriptProbe(ocr.OCRProbe):
    def __init__(self, script):
        self.script = script

    def _command(self, arguments):
        return (sys.executable, "-c", self.script, *arguments)


def test_worker_reply_preserves_safe_guard_diagnostic(profile, monkeypatch, tmp_path):
    diagnostic = "spawn:Popen:paddle.base.core:97"

    def blocked(*args):
        raise ocr.OCRError("ocr_runtime_spawn_forbidden", diagnostic_type=diagnostic)

    monkeypatch.setattr(ocr, "_infer", blocked)
    monkeypatch.setattr(ocr.resource, "setrlimit", lambda *args: None)
    request = ocr.ProbeRequest(
        bitmap_base64=ocr.base64.b64encode(bitmap()).decode(), profile=profile
    )
    with (tmp_path / "incoming").open("w+b") as incoming, (tmp_path / "reply").open("w+b") as reply:
        incoming.write(request.model_dump_json().encode())
        incoming.seek(0)
        assert ocr._worker([str(incoming.fileno()), str(reply.fileno()), "262144", "262144"]) == 0
        reply.seek(0)
        result = ocr.ProbeReply.model_validate_json(reply.read())
    assert result.error_code == "ocr_runtime_spawn_forbidden"
    assert result.diagnostic_type == diagnostic


@pytest.mark.parametrize("kind", ["timeout", "crash", "overflow", "invalid_json"])
def test_owned_probe_is_bounded_and_reaped(profile, kind):
    script = {
        "timeout": "import time;time.sleep(30)",
        "crash": "import os;os._exit(7)",
        "overflow": "import os,sys;os.write(int(sys.argv[2]),b'x'*300000)",
        "invalid_json": "import os,sys;os.write(int(sys.argv[2]),b'{}')",
    }[kind]
    limits = profile.limits.model_copy(update={"page_deadline_seconds": 0.2})
    selected = profile.model_copy(update={"limits": limits})
    with pytest.raises(ocr.OCRError) as raised:
        ScriptProbe(script).run(bitmap(), selected)
    assert raised.value.receipt is not None and raised.value.receipt.reaped
    assert raised.value.receipt.elapsed_seconds < 3


def test_pre_cancelled_probe_does_not_start_child(profile):
    cancelled = threading.Event()
    cancelled.set()
    with pytest.raises(ocr.OCRError, match="ocr_cancelled") as raised:
        ocr.OCRProbe().run(bitmap(), profile, cancelled=cancelled)
    assert raised.value.receipt is None


def test_real_worker_absence_is_recorded_without_importing_provider(profile):
    with pytest.raises(ocr.OCRError, match="ocr_unprovisioned") as raised:
        ocr.OCRProbe().run(bitmap(), profile)
    assert raised.value.receipt.reaped


def test_probe_failure_retains_input_and_receipt_without_existing_runtime(profile, tmp_path):
    output = tmp_path / "probe"
    receipt = ocr.compatibility_probe(profile, output)
    assert receipt["status"] == "failed" and receipt["error_code"] == "ocr_unprovisioned"
    assert (output / "input.png").is_file() and (output / "READY.json").is_file()
    assert not receipt["provider_readiness"]
    assert "paddleocr" not in sys.modules
    with pytest.raises(FileExistsError):
        ocr.compatibility_probe(profile, output)


@pytest.fixture
def fake_provider(monkeypatch, declared):
    calls = {}

    class Pixels:
        def __getitem__(self, selection):
            calls["pixel_selection"] = selection
            return self

        def copy(self):
            return self

    class Manager:
        def _get_model_local_path(self, name):
            raise AssertionError("must never access a provider-selected model")

    manager = Manager()

    class Provider:
        def __init__(self, **kwargs):
            calls["kwargs"] = kwargs

        def predict_iter(self, pixels):
            yield response()

        def close(self):
            calls["closed"] = True

    modules = {
        "paddle": SimpleNamespace(),
        "numpy": SimpleNamespace(array=lambda image: Pixels()),
        "yaml": SimpleNamespace(
            safe_load=lambda payload: {
                "Global": {"model_name": payload.decode().split("model_name: ")[1].strip()}
            }
        ),
        "paddleocr": SimpleNamespace(PaddleOCR=Provider),
        "paddlex.inference.utils.official_models": SimpleNamespace(official_models=manager),
    }
    original = ocr.importlib.import_module
    monkeypatch.setattr(
        ocr.importlib, "import_module", lambda name: modules.get(name) or original(name)
    )
    monkeypatch.setattr(ocr, "require_versions", lambda: dict(ocr.VERSIONS))
    monkeypatch.setattr(ocr.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(ocr.platform, "machine", lambda: "arm64")
    return calls, modules, manager


def test_simulated_provider_uses_only_local_cpu_components(declared, fake_provider):
    calls, _, _ = fake_provider
    capture = ocr._infer(bitmap(), declared)
    kwargs = calls["kwargs"]
    for option in (
        "use_doc_orientation_classify",
        "use_doc_unwarping",
        "use_textline_orientation",
        "enable_hpi",
        "enable_mkldnn",
    ):
        assert kwargs[option] is False
    assert kwargs["device"] == "cpu" and kwargs["text_rec_score_thresh"] == 0.0
    assert Path(kwargs["text_detection_model_dir"]).is_dir()
    assert Path(kwargs["text_recognition_model_dir"]).is_dir()
    assert kwargs["text_recognition_model_name"] == "en_PP-OCRv5_mobile_rec"
    assert calls["pixel_selection"][2].step == -1  # RGB bitmap -> SDK BGR input
    assert calls["closed"] is True and len(capture.regions) == 2


def test_sdk_import_can_handle_missing_optional_tools_without_swallowed_spawn_failure(
    declared, fake_provider, monkeypatch
):
    original = ocr.importlib.import_module
    monkeypatch.setattr(ocr.shutil, "which", lambda tool: None)

    def importing(name):
        if name == "paddleocr":
            for tool in ("nvcc", "ccache"):
                try:
                    subprocess.check_output(["which", tool], stderr=subprocess.DEVNULL)
                except subprocess.CalledProcessError:
                    pass  # The pinned SDK treats optional tools as absent.
        return original(name)

    monkeypatch.setattr(ocr.importlib, "import_module", importing)
    assert len(ocr._infer(bitmap(), declared).regions) == 2


def test_import_query_shim_is_removed_before_model_construction(declared, fake_provider):
    _, modules, _ = fake_provider
    base = modules["paddleocr"].PaddleOCR

    class Provider(base):
        def __init__(self, **kwargs):
            subprocess.check_output(["which", "ccache"])
            super().__init__(**kwargs)

    modules["paddleocr"].PaddleOCR = Provider
    with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
        ocr._infer(bitmap(), declared)


def test_sdk_core_avx_import_check_can_finish_on_native_arm64(
    declared, fake_provider, arm64_sdk, monkeypatch
):
    original = ocr.importlib.import_module
    order = []

    def importing(name):
        if name == "paddle":
            order.append(name)
            assert arm64_sdk["has_avx"]() == (False, b"", b"")
        elif name == "paddleocr":
            assert order == ["paddle"]  # PaddleX can otherwise defer the runtime import.
        return original(name)

    monkeypatch.setattr(ocr.importlib, "import_module", importing)
    capture = ocr._infer(bitmap(), declared)
    assert len(capture.regions) == 2
    assert capture.identities["architecture_policy"] == "native-arm64-no-x86-avx-v1"


def test_core_avx_shim_is_removed_before_model_construction(declared, fake_provider, arm64_sdk):
    _, modules, _ = fake_provider
    base = modules["paddleocr"].PaddleOCR

    class Provider(base):
        def __init__(self, **kwargs):
            arm64_sdk["has_avx"]()
            super().__init__(**kwargs)

    modules["paddleocr"].PaddleOCR = Provider
    with pytest.raises(ocr.OCRError, match="ocr_runtime_spawn_forbidden"):
        ocr._infer(bitmap(), declared)


@pytest.mark.parametrize("swallowed", [False, True])
def test_spawn_diagnostic_survives_direct_and_swallowed_sdk_requests(
    declared, fake_provider, swallowed
):
    _, modules, _ = fake_provider
    base = modules["paddleocr"].PaddleOCR

    class Provider(base):
        def __init__(self, **kwargs):
            try:
                subprocess.Popen(["secret-executable", "secret-argument"])
            except ocr.OCRError:
                if not swallowed:
                    raise
            super().__init__(**kwargs)

    modules["paddleocr"].PaddleOCR = Provider
    with pytest.raises(ocr.OCRError) as raised:
        ocr._infer(bitmap(), declared)
    assert raised.value.code == "ocr_runtime_spawn_forbidden"
    assert raised.value.diagnostic_type == "spawn:Popen:other"


@pytest.mark.parametrize(
    "fault",
    ["implicit_model", "network", "spawn", "swallowed_network", "changed_asset", "empty_response"],
)
def test_simulated_provider_cannot_hide_fallback_acquisition_or_bad_output(
    declared, fake_provider, fault
):
    _, modules, manager = fake_provider
    base = modules["paddleocr"].PaddleOCR

    class FaultProvider(base):
        def __init__(self, **kwargs):
            if fault == "implicit_model":
                manager._get_model_local_path("hidden_model")
            elif fault in {"network", "swallowed_network"}:
                try:
                    socket.create_connection(("127.0.0.1", 9))
                except ocr.OCRError:
                    if fault != "swallowed_network":
                        raise
            elif fault == "spawn":
                subprocess.Popen([sys.executable, "-c", "pass"])
            super().__init__(**kwargs)

        def predict_iter(self, pixels):
            if fault == "changed_asset":
                Path(declared.ocr.assets[0].path).write_bytes(b"changed")
            if fault != "empty_response":
                yield response()

    modules["paddleocr"].PaddleOCR = FaultProvider
    with pytest.raises(ocr.OCRError):
        ocr._infer(bitmap(), declared)


def test_probe_kills_owned_helper_when_leader_exits_early(profile, tmp_path):
    target = tmp_path / "helper.pid"
    script = (
        "import os,subprocess,sys; "
        "child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)']); "
        f"open({str(target)!r},'w').write(str(child.pid)); os._exit(7)"
    )
    with pytest.raises(ocr.OCRError):
        ScriptProbe(script).run(bitmap(), profile)
    pid = int(target.read_text())
    observed = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], text=True, capture_output=True)
    # The OS may retain an adopted zombie briefly; it must no longer execute.
    assert not observed.stdout.strip() or observed.stdout.strip().startswith("Z")


def test_cancelled_live_probe_is_reaped(profile):
    cancelled = threading.Event()
    timer = threading.Timer(0.15, cancelled.set)
    timer.start()
    try:
        with pytest.raises(ocr.OCRError, match="ocr_cancelled") as raised:
            ScriptProbe("import time;time.sleep(30)").run(bitmap(), profile, cancelled=cancelled)
        assert raised.value.receipt.reaped
    finally:
        timer.cancel()


def test_mocked_compatibility_output_preserves_capture_and_raw_pixel_drawing(
    declared, tmp_path, monkeypatch
):
    def simulated(probe, image, selected, **kwargs):
        result = response()
        result["rec_polys"] = copy.deepcopy(result["dt_polys"])
        result["rec_texts"] = ["INVOICE TEST 2048", "TOTAL USD 123.45"]
        result["rec_scores"] = [0.9, 0.8]
        capture = ocr.parse_result(result, image, selected, {"execution": "simulated-test-only"})
        receipt = ocr.ProbeReceipt(
            pid=1, returncode=0, elapsed_seconds=0.1, output_bytes=1, terminated=False, reaped=True
        )
        return capture, receipt

    monkeypatch.setattr(ocr.OCRProbe, "run", simulated)
    output = tmp_path / "synthetic-contract-probe"
    receipt = ocr.compatibility_probe(declared, output)
    assert receipt["status"] == "passed" and receipt["text_check"]
    assert receipt["identities"]["execution"] == "simulated-test-only"
    assert (output / "capture.json").is_file() and (output / "raw-polygons.png").is_file()
    assert receipt["canonical_alignment_verified"] is False


def test_failed_probe_saves_guard_source_diagnostic_without_capture(profile, tmp_path, monkeypatch):
    diagnostic = "spawn:Popen:paddle.base.core:97"

    def blocked(*args, **kwargs):
        raise ocr.OCRError("ocr_runtime_spawn_forbidden", diagnostic_type=diagnostic)

    monkeypatch.setattr(ocr.OCRProbe, "run", blocked)
    output = tmp_path / "diagnostic-probe"
    result = ocr.compatibility_probe(profile, output)
    saved = ocr.json.loads((output / "READY.json").read_text())
    assert saved == result
    assert result["error_code"] == "ocr_runtime_spawn_forbidden"
    assert result["diagnostic_type"] == diagnostic
    assert not result["provider_readiness"] and not (output / "capture.json").exists()


@pytest.mark.parametrize("value", [0, -1, float("nan"), True])
def test_invalid_finite_budget_is_rejected_before_child(profile, value):
    selected = profile.model_copy(
        update={"limits": profile.limits.model_copy(update={"page_deadline_seconds": value})}
    )
    with pytest.raises(ocr.OCRError):
        ocr.OCRProbe().run(bitmap(), selected)


def test_cleanup_permission_denial_is_a_safe_retained_failure(profile, monkeypatch):
    def denied(*args):
        raise PermissionError("controlled denial")

    monkeypatch.setattr(os, "killpg", denied)
    with pytest.raises(ocr.OCRError, match="ocr_cleanup_failed") as raised:
        ScriptProbe("import os;os._exit(7)").run(bitmap(), profile)
    assert raised.value.receipt.reaped and raised.value.receipt.returncode == 7


@pytest.mark.parametrize("value", [0.25, True])
def test_sdk_scalar_confidence_is_unwrapped_without_accepting_boolean(profile, value):
    class SDKScalar:
        def item(self):
            return value

    raw = response()
    raw["rec_scores"] = [SDKScalar()]
    if value is True:
        with pytest.raises(ocr.OCRError):
            ocr.parse_result(raw, bitmap(), profile, {})
    else:
        assert ocr.parse_result(raw, bitmap(), profile, {}).regions[0].score == 0.25
