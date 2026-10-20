"""Explicit local calibration-review policy. No provider, labels or storage mutation.

The operator supplies the expected review digest. This is inspectable policy enforcement,
not authentication against a filesystem owner who can replace both data and trusted inputs.
"""

import hashlib
import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import Field

from extraction_workbench.config import DeclaredOCR, ProcessingProfile
from extraction_workbench.contracts import Sha256, StrictRecord, VersionIdentity

ROOT = Path(__file__).resolve().parents[2]
AUDIT_POLICY = "extract-reviewed-ocr-rules-v1"
ACCEPTED_REVIEW_SHA256 = "cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6"
COMPONENTS = (
    "src/extraction_workbench/adapters/pdf.py",
    "src/extraction_workbench/evidence.py",
    "src/extraction_workbench/adapters/ocr.py",
    "src/extraction_workbench/routing.py",
    "uv.lock",
)


class AuditGateError(ValueError):
    """Fixed safe codes only."""


class AuditAuthorization(StrictRecord):
    version: Literal["extract-reviewed-ocr-rules-v1"]
    collection: str = Field(min_length=1, max_length=4096)
    review: str = Field(min_length=1, max_length=4096)
    collection_sha256: Sha256
    collection_ready_sha256: Sha256
    review_sha256: Sha256
    configuration_sha256: Sha256
    components: tuple[tuple[str, Sha256], ...]
    authorization_sha256: Sha256


def _require(condition: object, code: str = "audit_invalid") -> None:
    if not condition:
        raise AuditGateError(code)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _path(path: Path) -> Path:
    path = path.absolute()
    _require(".." not in path.parts and len(str(path)) <= 4096, "audit_unsafe_path")
    _require(not any(p.is_symlink() for p in (path, *path.parents)), "audit_unsafe_path")
    return path


def _member(root: Path, name: str) -> Path:
    _require(bool(re.fullmatch(r"[A-Za-z0-9_./-]+", name)), "audit_unsafe_member")
    _require(
        not name.startswith("/") and all(p not in {"", ".", ".."} for p in name.split("/")),
        "audit_unsafe_member",
    )
    return _path(root / name)


def _read(path: Path, maximum: int = 4_000_000) -> bytes:
    try:
        path = _path(path)
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            _require(stat.S_ISREG(info.st_mode) and info.st_size <= maximum, "audit_member_limit")
            data = stream.read(maximum + 1)
            _require(len(data) == info.st_size, "audit_member_changed")
            return data
    except OSError:
        raise AuditGateError("audit_unavailable") from None


def _pairs(values: list[tuple[str, Any]]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for key, value in values:
        _require(key not in data, "audit_duplicate_key")
        data[key] = value
    return data


def _json(data: bytes) -> dict[str, Any]:
    def nonfinite(_: str) -> Any:
        raise AuditGateError("audit_nonfinite")

    value = json.loads(data, object_pairs_hook=_pairs, parse_constant=nonfinite)
    _require(isinstance(value, dict))
    return cast(dict[str, Any], value)


def _accepted_decisions(
    manifest: dict[str, Any], decision: dict[str, Any], ready: dict[str, Any]
) -> None:
    _require(decision["schema_version"] == "extract-overlay-review-v1")
    _require(
        isinstance(decision["reviewer"], str) and decision["reviewer"].strip(),
        "audit_reviewer_missing",
    )
    _require(datetime.fromisoformat(decision["reviewed_at"]).utcoffset() is not None)
    _require(decision["systematic_displacement"] is False, "audit_displacement_unresolved")
    entries = manifest["entries"]
    _require(isinstance(entries, list) and 10 <= len(entries) <= 64)
    for entry in entries:
        _require(
            isinstance(entry["id"], str)
            and 0 < len(entry["id"]) <= 128
            and isinstance(entry["source_sha256"], str)
            and re.fullmatch(r"[a-f0-9]{64}", entry["source_sha256"])
            and type(entry["page_number"]) is int
            and entry["page_number"] > 0
            and type(entry["primary"]) is bool
            and type(entry["multipage"]) is bool
            and type(entry["cropped"]) is bool
            and type(entry["rotation"]) is int
            and entry["rotation"] in (0, 90, 180, 270)
            and entry["method"] in ("native", "paddleocr"),
            "audit_invalid_entry",
        )
    _require(ready["overlay_count"] == len(entries) and ready["primary_count"] == 10)
    _require(len({e["id"] for e in entries}) == len(entries), "audit_duplicate_entry")
    primary = [e for e in entries if e["primary"] is True]
    _require(
        len(primary) == 10 and len({(e["source_sha256"], e["page_number"]) for e in primary}) == 10,
        "audit_duplicate_entry",
    )
    _require(
        sum(e["method"] == "native" for e in primary) == 6
        and sum(e["method"] == "paddleocr" for e in primary) == 4,
        "audit_coverage_missing",
    )
    multi: dict[str, set[int]] = {}
    for entry in primary:
        if entry["multipage"]:
            multi.setdefault(entry["source_sha256"], set()).add(entry["page_number"])
    _require(any(len(pages) >= 2 for pages in multi.values()), "audit_coverage_missing")
    _require(
        any(e["rotation"] for e in primary)
        and any(e["cropped"] for e in primary)
        and sum(e["multipage"] is True for e in primary) >= 2,
        "audit_coverage_missing",
    )
    _require(set(decision["decisions"]) == {e["id"] for e in primary}, "audit_decisions_incomplete")
    for item in decision["decisions"].values():
        _require(
            item["decision"] == "accepted"
            and isinstance(item["reason"], str)
            and item["reason"].strip(),
            "audit_decisions_incomplete",
        )


def load_audit(
    collection: Path,
    review: Path,
    profile: ProcessingProfile,
    *,
    expected_review_sha256: str = ACCEPTED_REVIEW_SHA256,
) -> AuditAuthorization:
    """Read a bounded accepted collection, explicit human record and current geometry policy."""
    try:
        profile = ProcessingProfile.model_validate(profile)
        _require(
            profile.mode == "rules"
            and isinstance(profile.ocr, DeclaredOCR)
            and profile.ocr.engine == "paddleocr",
            "audit_profile_mismatch",
        )
        collection, review = _path(collection), _path(review)
        _require(collection not in review.parents, "audit_review_must_be_separate")
        review_bytes = _read(review)
        _require(_sha(review_bytes) == expected_review_sha256, "audit_review_hash_mismatch")
        decision = _json(review_bytes)
        ready_bytes = _read(collection / "READY.json")
        ready = _json(ready_bytes)
        _require(ready["version"] == "extract-evidence-review-ready-v1")
        _require(
            _sha(ready_bytes) == decision["collection_ready_sha256"], "audit_collection_mismatch"
        )
        files = ready["files"]
        _require(isinstance(files, dict) and 0 < len(files) <= 256)
        _require({"manifest.json", "review-template.json", "index.html"} <= files.keys())
        total = 0
        for name, digest in files.items():
            _require(
                isinstance(name, str)
                and isinstance(digest, str)
                and re.fullmatch(r"[a-f0-9]{64}", digest)
            )
            data = _read(_member(collection, name), 20_000_000)
            total += len(data)
            _require(total <= 100_000_000, "audit_member_limit")
            _require(_sha(data) == digest, "audit_member_hash_mismatch")
        found = set()
        for directory, dirs, members in os.walk(collection, followlinks=False):
            for name in (*dirs, *members):
                _path(Path(directory) / name)
            for name in members:
                found.add((Path(directory) / name).relative_to(collection).as_posix())
                _require(len(found) <= 257, "audit_member_limit")
        _require(found == set(files) | {"READY.json"}, "audit_member_inventory_mismatch")
        manifest_bytes = _read(collection / "manifest.json")
        manifest = _json(manifest_bytes)
        _require(manifest["version"] == "extract-evidence-review-v1")
        _require(
            _sha(manifest_bytes) == ready["collection_sha256"] == decision["collection_sha256"],
            "audit_collection_mismatch",
        )
        _require(
            files["review-template.json"] == decision["template_sha256"], "audit_template_mismatch"
        )
        _accepted_decisions(manifest, decision, ready)
        provenance = manifest["provenance"]
        original = provenance["ocr"]["original_receipt"]
        mixed = provenance["mixed"]["original_receipt"]
        _require(
            original["configuration_sha256"]
            == mixed["configuration_sha256"]
            == profile.configuration_sha256,
            "audit_profile_mismatch",
        )
        expected = {
            "src/extraction_workbench/" + name: provenance["history"][name]["current_sha256"]
            for name in ("adapters/pdf.py", "evidence.py", "adapters/ocr.py")
        }
        expected["src/extraction_workbench/routing.py"] = mixed["code_sha256"]["routing.py"]
        expected["uv.lock"] = original["lock_sha256"]
        _require(expected["uv.lock"] == mixed["lock_sha256"], "audit_geometry_stale")
        components = tuple((name, _sha(_read(ROOT / name))) for name in COMPONENTS)
        _require(
            all(expected[name] == digest for name, digest in components), "audit_geometry_stale"
        )
        content: dict[str, Any] = dict(
            version=AUDIT_POLICY,
            collection_sha256=ready["collection_sha256"],
            collection_ready_sha256=_sha(ready_bytes),
            review_sha256=_sha(review_bytes),
            configuration_sha256=profile.configuration_sha256,
            components=components,
        )
        return AuditAuthorization(
            collection=str(collection),
            review=str(review),
            authorization_sha256=_sha(
                json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            ),
            **content,
        )
    except AuditGateError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise AuditGateError("audit_invalid") from None


def verify_audit(
    authorization: AuditAuthorization, profile: ProcessingProfile
) -> AuditAuthorization:
    """Re-read the hash-bound operator record; a typed token or boolean alone grants nothing."""
    try:
        authorization = AuditAuthorization.model_validate(authorization)
        actual = load_audit(
            Path(authorization.collection),
            Path(authorization.review),
            profile,
            expected_review_sha256=authorization.review_sha256,
        )
        _require(actual == authorization, "audit_authorization_mismatch")
        return actual
    except AuditGateError:
        raise
    except (ValueError, TypeError):
        raise AuditGateError("audit_invalid") from None


def audit_identity(authorization: AuditAuthorization) -> VersionIdentity:
    return VersionIdentity(
        component="ocr",
        version=AUDIT_POLICY,
        content_sha256=authorization.authorization_sha256,
    )


def audit_documents(
    authorization: AuditAuthorization, profile: ProcessingProfile
) -> dict[str, bytes]:
    verify_audit(authorization, profile)
    root = Path(authorization.collection)
    documents = {
        "audit-review.json": _read(Path(authorization.review)),
        "audit-manifest.json": _read(root / "manifest.json"),
        "audit-collection-ready.json": _read(root / "READY.json"),
    }
    verify_saved_audit(authorization, documents, profile)
    return documents


def verify_saved_audit(
    authorization: AuditAuthorization, documents: dict[str, bytes], profile: ProcessingProfile
) -> AuditAuthorization:
    """Validate frozen batch provenance without claiming a new current-host/provider check."""
    try:
        authorization = AuditAuthorization.model_validate(authorization)
        content = authorization.model_dump(
            mode="json", exclude={"collection", "review", "authorization_sha256"}
        )
        actual = _sha(
            json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        )
        _require(actual == authorization.authorization_sha256, "audit_authorization_mismatch")
        _require(
            authorization.configuration_sha256 == profile.configuration_sha256,
            "audit_profile_mismatch",
        )
        _require(
            _sha(documents["audit-review.json"]) == authorization.review_sha256,
            "audit_review_hash_mismatch",
        )
        _require(
            _sha(documents["audit-manifest.json"]) == authorization.collection_sha256,
            "audit_collection_mismatch",
        )
        _require(
            _sha(documents["audit-collection-ready.json"]) == authorization.collection_ready_sha256,
            "audit_collection_mismatch",
        )
        manifest = _json(documents["audit-manifest.json"])
        review = _json(documents["audit-review.json"])
        ready = _json(documents["audit-collection-ready.json"])
        _require(ready["version"] == "extract-evidence-review-ready-v1")
        _require(manifest["version"] == "extract-evidence-review-v1")
        _require(
            ready["collection_sha256"]
            == review["collection_sha256"]
            == authorization.collection_sha256
        )
        _require(review["collection_ready_sha256"] == authorization.collection_ready_sha256)
        _require(review["template_sha256"] == ready["files"]["review-template.json"])
        _require(ready["files"]["manifest.json"] == authorization.collection_sha256)
        _accepted_decisions(manifest, review, ready)
        return authorization
    except AuditGateError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError):
        raise AuditGateError("audit_snapshot_invalid") from None
