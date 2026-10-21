"""Fixed-observation preflight and explicitly simulated acceptance controls; no real model run."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
import test_model_mapping as mapping_controls

from extraction_workbench.baseline import BaselineError, checked_file, digest, encoded, read_file
from extraction_workbench.config import canonical_sha256
from extraction_workbench.contracts import Document, SourceObject
from extraction_workbench.mapping import BOUNDARY_VERSION, check_document_boundary
from extraction_workbench.pipeline import PipelineRun

context = mapping_controls.context  # Register the existing disposable pytest fixture locally.


def fixed_observation_preflight(root: Path, *, ready_sha256: str) -> dict:
    """Inspect only a bound saved extraction run; never labels, inference or runtime writes."""
    raw = read_file(root, "READY.json")
    if digest(raw) != ready_sha256:
        raise BaselineError("frozen_run_identity_mismatch")
    receipt = json.loads(raw)
    if receipt.get("version") != "extract-audited-rules-batch-v1":
        raise BaselineError("audited_fixed_observations_required")
    files = receipt.get("files")
    if not isinstance(files, dict) or len(files) > 128:
        raise BaselineError("invalid_run_members")
    for name, sha in files.items():
        checked_file(root, name, sha)

    def read(name):
        if name not in files:
            raise BaselineError("missing_frozen_member")
        return checked_file(root, name, files[name])

    intended = json.loads(read("source-inputs.json"))
    count = receipt.get("intended_case_count")
    if type(count) is not int or not 1 <= count <= 12 or len(intended) != count:
        raise BaselineError("incomplete_case_denominator")
    if (
        receipt.get("execution_complete") is not True
        or receipt.get("prediction_count") != count
        or receipt.get("unpredicted_case_ids") != []
    ):
        raise BaselineError("incomplete_baseline_execution")
    case_ids = [item["case_id"] for item in intended]
    if len(set(case_ids)) != count or any(
        not isinstance(case, str) or not case.startswith("dev-") or "/" in case or ".." in case
        for case in case_ids
    ):
        raise BaselineError("invalid_case_identity")
    snapshots = []
    attempts = set()
    documents = set()
    for item in intended:
        case = item["case_id"]
        prefix = f"cases/{case}"
        ingestion = json.loads(read(prefix + "/ingestion.json"))
        source = SourceObject.model_validate_json(encoded(ingestion["source"]))
        document = Document.model_validate_json(encoded(ingestion["document"]))
        result = PipelineRun.model_validate_json(read(prefix + "/pipeline.json"))
        if (
            source.content_sha256 != item["sha256"]
            or source.byte_count != item["byte_count"]
            or document.source_sha256 != source.content_sha256
            or result.attempt.document_id != document.document_id
            or result.attempt.attempt_id in attempts
            or document.document_id in documents
            or result.attempt.state not in {"failed", "succeeded", "interrupted"}
        ):
            raise BaselineError("frozen_case_join_mismatch")
        attempts.add(result.attempt.attempt_id)
        documents.add(document.document_id)
        if tuple(p.page_number for p in result.observations) != tuple(
            range(1, source.page_count + 1)
        ) or any(
            p.state != "observed"
            or p.attempt_id != result.attempt.attempt_id
            or source.artifact_id not in p.source_artifact_ids
            for p in result.observations
        ):
            raise BaselineError("incomplete_observation_coverage")
        decision = check_document_boundary(source, document, result.attempt, result.observations)
        snapshots.append(
            dict(
                case_id=case,
                source_sha256=source.content_sha256,
                document_id=str(document.document_id),
                source_attempt_id=str(result.attempt.attempt_id),
                pipeline_member_sha256=files[prefix + "/pipeline.json"],
                observation_sha256=[canonical_sha256(p) for p in result.observations],
                page_count=source.page_count,
                methods=[p.method for p in result.observations],
                boundary_eligible=decision.accepted,
                diagnostics=list(decision.diagnostics),
                error_code=decision.failure.code if decision.failure else None,
                model_invoked=False,
                model_behavior="unmeasured",
                host_declarations="not_supplied",
            )
        )
    return dict(
        version="extract-fixed-observation-preflight-v1",
        execution_kind="read_only_preflight",
        source_ready_sha256=ready_sha256,
        source_batch_id=receipt["batch_id"],
        boundary_version=BOUNDARY_VERSION,
        intended_case_count=count,
        retained_case_count=len(snapshots),
        boundary_eligible_count=sum(c["boundary_eligible"] for c in snapshots),
        model_request_count=0,
        model_quality="unmeasured",
        quality_gate="not_assessed",
        proposal_only=True,
        approval_available=False,
        cases=snapshots,
    )


@pytest.fixture
def frozen_run(context, tmp_path):
    c = context
    root = tmp_path / "saved-run"
    root.mkdir()
    hashes = {}

    def save(name, value):
        data = encoded(value)
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        hashes[name] = digest(data)

    intended = []
    for number in (1, 2):
        case = f"dev-{number:03}"
        source = c["source"]
        document = c["document"].model_copy(update={"document_id": uuid4()})
        attempt = c["attempt"].model_copy(
            update={
                "attempt_id": uuid4(),
                "document_id": document.document_id,
                "state": "interrupted",
                "finished_at": c["attempt"].started_at,
                "reason": None,
            }
        )
        # Build the terminal summary from the existing validated failure contract.
        from extraction_workbench.contracts import Attempt, Failure

        failure = Failure(
            code="attempt_interrupted",
            message="Synthetic saved baseline failure.",
            stage="mapping",
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            page_number=None,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
        attempt = Attempt.model_validate_json(
            encoded({**attempt.model_dump(mode="json"), "reason": failure.model_dump(mode="json")})
        )
        page = c["observations"][0].model_copy(update={"attempt_id": attempt.attempt_id})
        if number == 2:
            regions = (page.regions[0].model_copy(update={"text": "Statement"}), *page.regions[1:])
            page = page.model_copy(
                update={"regions": regions, "text": "\n".join(r.text or "" for r in regions)}
            )
        result = PipelineRun(
            attempt=attempt, candidate=None, observations=(page,), workers=(), artifacts=()
        )
        save(
            f"cases/{case}/ingestion.json",
            dict(source=source.model_dump(mode="json"), document=document.model_dump(mode="json")),
        )
        save(f"cases/{case}/pipeline.json", result.model_dump(mode="json"))
        intended.append(
            dict(case_id=case, sha256=source.content_sha256, byte_count=source.byte_count)
        )
    save("source-inputs.json", intended)
    receipt = dict(
        version="extract-audited-rules-batch-v1",
        intended_case_count=2,
        prediction_count=2,
        execution_complete=True,
        unpredicted_case_ids=[],
        batch_id=str(uuid4()),
        files=hashes,
    )
    data = encoded(receipt)
    (root / "READY.json").write_bytes(data)
    return root, digest(data)


def test_read_only_preflight_keeps_eligible_and_blocked_cases_separate(frozen_run):
    root, sha = frozen_run
    before = {str(p): digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
    report = fixed_observation_preflight(root, ready_sha256=sha)
    assert report["intended_case_count"] == report["retained_case_count"] == 2
    assert report["boundary_eligible_count"] == 1
    assert report["model_request_count"] == 0 and report["model_quality"] == "unmeasured"
    assert [c["boundary_eligible"] for c in report["cases"]] == [True, False]
    assert all(c["host_declarations"] == "not_supplied" for c in report["cases"])
    assert before == {str(p): digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize(
    "fault",
    [
        "ready",
        "member",
        "missing",
        "case_count",
        "prediction_count",
        "duplicate_case",
        "foreign_source",
        "partial_page",
    ],
)
def test_changed_or_incomplete_frozen_run_never_becomes_a_smaller_denominator(frozen_run, fault):
    root, sha = frozen_run
    ready = json.loads((root / "READY.json").read_bytes())
    if fault == "ready":
        (root / "READY.json").write_bytes(b"{}")
    elif fault in {"member", "missing"}:
        path = root / "cases/dev-001/pipeline.json"
        if fault == "missing":
            path.unlink()
        else:
            path.write_bytes(b"{}")
    else:
        if fault == "case_count":
            ready["intended_case_count"] = 1
        elif fault == "prediction_count":
            ready["prediction_count"] = 1
        else:
            name = (
                "source-inputs.json"
                if fault in {"duplicate_case", "foreign_source"}
                else "cases/dev-001/pipeline.json"
            )
            data = json.loads((root / name).read_bytes())
            if fault == "duplicate_case":
                data[1]["case_id"] = data[0]["case_id"]
            elif fault == "foreign_source":
                data[0]["sha256"] = "f" * 64
            else:
                data["observations"] = []
            payload = encoded(data)
            (root / name).write_bytes(payload)
            ready["files"][name] = digest(payload)
        data = encoded(ready)
        (root / "READY.json").write_bytes(data)
        sha = digest(data)
    with pytest.raises((BaselineError, ValueError, OSError)):
        fixed_observation_preflight(root, ready_sha256=sha)


@pytest.mark.parametrize(
    "fault,expected",
    [
        ("syntax", "succeeded"),
        ("schema", "succeeded"),
        ("foreign", "failed"),
        ("truncated", "failed"),
        ("ambiguous", "succeeded"),
        ("unreadable", "succeeded"),
        ("wrong_valid", "succeeded"),
    ],
)
def test_simulated_controls_on_identical_observations_are_not_real_quality(
    context, fault, expected
):
    c = context
    before = tuple(canonical_sha256(p) for p in c["observations"])
    c["provider"].fault = fault
    c["provider"].at = 1
    result = mapping_controls.run(c)
    assert result.attempt.state == expected, result.attempt.reason
    assert before == tuple(canonical_sha256(p) for p in result.observations)
    if fault in {"syntax", "schema"}:
        assert len(c["provider"].calls) == 4
        assert c["provider"].calls[0][0] == c["provider"].calls[1][0]
    elif fault == "wrong_valid":
        assert result.candidate.vendor_name.value == "Vendor"
        assert result.candidate.vendor_name.value != "ACME"
        assert len(c["provider"].calls) == 3
    elif fault in {"ambiguous", "unreadable"}:
        assert result.candidate.vendor_name.status == fault
        assert result.candidate.vendor_name.value is None
    else:
        assert result.candidate is None and len(c["provider"].calls) == 1
