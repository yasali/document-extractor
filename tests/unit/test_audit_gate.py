"""Independent local review records; no provider or real-corpus operation."""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from extraction_workbench.audit_gate import AuditGateError, load_audit, verify_audit
from extraction_workbench.config import DeclaredOCR, LocalAsset, load_profile

ROOT = Path(__file__).resolve().parents[2]


def payload(value):
    return json.dumps(value, sort_keys=True).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def selected_profile(**limits):
    p = load_profile(ROOT / "configs/extract-rules.toml")
    return p.model_copy(
        update={
            "limits": p.limits.model_copy(update=limits),
            "ocr": DeclaredOCR(
                **{
                    **p.ocr.model_dump(),
                    "state": "declared",
                    "runtime_version": "3.3.1",
                    "assets": (
                        LocalAsset(name="fixed", path="/fixed-no-inference", sha256="0" * 64),
                    ),
                }
            ),
        }
    )


def make_gate(tmp_path, profile=None):
    p = profile or selected_profile()
    root = tmp_path / "collection"
    root.mkdir()
    components = {
        name: sha((ROOT / name).read_bytes())
        for name in (
            "src/extraction_workbench/adapters/pdf.py",
            "src/extraction_workbench/evidence.py",
            "src/extraction_workbench/adapters/ocr.py",
            "src/extraction_workbench/routing.py",
            "uv.lock",
        )
    }
    entries = [
        dict(
            id=f"entry-{i}",
            primary=True,
            source_sha256=sha(str(4 if i == 5 else i).encode()),
            page_number=2 if i == 5 else 1,
            method="native" if i < 6 else "paddleocr",
            rotation=90 if i == 1 else 0,
            cropped=i == 2,
            multipage=i in (4, 5),
            anchor="printed value",
        )
        for i in range(10)
    ]
    provenance = dict(
        history={
            name: dict(current_sha256=components["src/extraction_workbench/" + name])
            for name in ("adapters/pdf.py", "evidence.py", "adapters/ocr.py")
        },
        mixed=dict(
            original_receipt=dict(
                code_sha256={"routing.py": components["src/extraction_workbench/routing.py"]},
                configuration_sha256=p.configuration_sha256,
                lock_sha256=components["uv.lock"],
            )
        ),
        ocr=dict(
            original_receipt=dict(
                configuration_sha256=p.configuration_sha256, lock_sha256=components["uv.lock"]
            )
        ),
    )
    manifest = dict(
        version="extract-evidence-review-v1",
        entries=entries,
        provenance=provenance,
        visual_review="unreviewed",
    )
    (root / "manifest.json").write_bytes(payload(manifest))
    (root / "review-template.json").write_bytes(payload({"decisions": {}}))
    (root / "index.html").write_text("Simulated review collection")
    ready = dict(
        version="extract-evidence-review-ready-v1",
        collection_sha256=sha(payload(manifest)),
        primary_count=10,
        overlay_count=10,
        visual_review="unreviewed",
        approval_available=False,
        files={f.name: sha(f.read_bytes()) for f in root.iterdir()},
    )
    (root / "READY.json").write_bytes(payload(ready))
    review = dict(
        schema_version="extract-overlay-review-v1",
        reviewer="learner",
        reviewed_at="2026-10-20T20:00:00+00:00",
        systematic_displacement=False,
        collection_sha256=ready["collection_sha256"],
        collection_ready_sha256=sha(payload(ready)),
        template_sha256=ready["files"]["review-template.json"],
        decisions={
            e["id"]: dict(decision="accepted", reason="Independent simulated acceptance.")
            for e in entries
        },
    )
    path = tmp_path / "review.json"
    path.write_bytes(payload(review))
    return p, root, path, sha(payload(review))


def test_gate_binds_exact_bytes_profile_and_revalidates(tmp_path):
    p, root, review, expected = make_gate(tmp_path)
    auth = load_audit(root, review, p, expected_review_sha256=expected)
    assert auth.review_sha256 == expected
    assert auth.configuration_sha256 == p.configuration_sha256
    assert verify_audit(auth, p) == auth
    review.write_text("{}")
    with pytest.raises(AuditGateError):
        verify_audit(auth, p)


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "review_hash",
        "partial",
        "rejected",
        "displacement",
        "collection",
        "template",
        "member",
        "symlink",
        "profile",
        "geometry",
        "duplicate",
        "coverage",
        "reviewer",
    ],
)
def test_bad_or_stale_gate_is_rejected(tmp_path, fault):
    p, root, review, expected = make_gate(tmp_path)
    value = json.loads(review.read_bytes())
    if fault == "missing":
        review.unlink()
    elif fault == "review_hash":
        expected = "f" * 64
    elif fault == "member":
        (root / "manifest.json").write_text("{}")
    elif fault == "symlink":
        review.unlink()
        review.symlink_to(root / "manifest.json")
    elif fault == "profile":
        p = selected_profile(max_document_rows=12)
    elif fault == "geometry":
        m = json.loads((root / "manifest.json").read_bytes())
        m["provenance"]["history"]["evidence.py"]["current_sha256"] = "f" * 64
        (root / "manifest.json").write_bytes(payload(m))
    elif fault in ("duplicate", "coverage"):
        m = json.loads((root / "manifest.json").read_bytes())
        if fault == "duplicate":
            m["entries"][-1] = copy.deepcopy(m["entries"][0])
        else:
            for e in m["entries"]:
                e["multipage"] = False
        (root / "manifest.json").write_bytes(payload(m))
    else:
        if fault == "partial":
            value["decisions"].pop("entry-0")
        elif fault == "rejected":
            value["decisions"]["entry-0"]["decision"] = "rejected"
        elif fault == "displacement":
            value["systematic_displacement"] = True
        elif fault == "collection":
            value["collection_sha256"] = "e" * 64
        elif fault == "template":
            value["template_sha256"] = "e" * 64
        elif fault == "reviewer":
            value["reviewer"] = ""
        review.write_bytes(payload(value))
        expected = sha(payload(value))
    if fault in {"geometry", "duplicate", "coverage"}:
        ready = json.loads((root / "READY.json").read_bytes())
        ready["files"]["manifest.json"] = sha((root / "manifest.json").read_bytes())
        ready["collection_sha256"] = ready["files"]["manifest.json"]
        (root / "READY.json").write_bytes(payload(ready))
        value["collection_sha256"] = ready["collection_sha256"]
        value["collection_ready_sha256"] = sha(payload(ready))
        review.write_bytes(payload(value))
        expected = sha(payload(value))
    codes = {
        "geometry": "audit_geometry_stale",
        "duplicate": "audit_duplicate_entry",
        "coverage": "audit_coverage_missing",
    }
    with pytest.raises(AuditGateError, match=codes.get(fault, ".*")):
        load_audit(root, review, p, expected_review_sha256=expected)


def resign(root, review):
    ready = json.loads((root / "READY.json").read_bytes())
    ready["files"] = {name: sha((root / name).read_bytes()) for name in ready["files"]}
    ready["collection_sha256"] = ready["files"]["manifest.json"]
    (root / "READY.json").write_bytes(payload(ready))
    value = json.loads(review.read_bytes())
    value.update(
        collection_sha256=ready["collection_sha256"], collection_ready_sha256=sha(payload(ready))
    )
    review.write_bytes(payload(value))
    return sha(payload(value))


@pytest.mark.parametrize(
    "fault",
    [
        "naive_date",
        "blank_reason",
        "extra_decision",
        "string_flag",
        "page_bool",
        "rotation",
        "fake_multipage",
        "extra_file",
        "unprovisioned",
    ],
)
def test_review_content_checks_are_independent_of_hash_verification(tmp_path, fault):
    p, root, review, expected = make_gate(tmp_path)
    value = json.loads(review.read_bytes())
    manifest = json.loads((root / "manifest.json").read_bytes())
    if fault == "naive_date":
        value["reviewed_at"] = "2026-10-20T20:00:00"
    elif fault == "blank_reason":
        value["decisions"]["entry-0"]["reason"] = " "
    elif fault == "extra_decision":
        value["decisions"]["foreign"] = {"decision": "accepted", "reason": "extra"}
    elif fault == "string_flag":
        manifest["entries"][0]["cropped"] = "true"
    elif fault == "page_bool":
        manifest["entries"][0]["page_number"] = True
    elif fault == "rotation":
        manifest["entries"][0]["rotation"] = 45
    elif fault == "fake_multipage":
        manifest["entries"][5]["source_sha256"] = sha(b"different-single-page")
    elif fault == "extra_file":
        (root / "unexpected").write_text("unlisted")
    elif fault == "unprovisioned":
        p = load_profile(ROOT / "configs/extract-rules.toml")
    (root / "manifest.json").write_bytes(payload(manifest))
    review.write_bytes(payload(value))
    expected = resign(root, review)
    with pytest.raises(AuditGateError):
        load_audit(root, review, p, expected_review_sha256=expected)


def test_typed_authorization_is_not_enough_when_snapshot_is_forged(tmp_path):
    p, c, r, sha = make_gate(tmp_path)
    auth = load_audit(c, r, p, expected_review_sha256=sha)
    wrong = auth.model_copy(update={"authorization_sha256": "f" * 64})
    with pytest.raises(AuditGateError, match="audit_authorization_mismatch"):
        verify_audit(wrong, p)
