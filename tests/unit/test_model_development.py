"""Source-only preparation contracts on fabricated snapshots; no extraction quality measured."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from test_document_boundary import snapshot

from extraction_workbench import model_development as dev
from extraction_workbench.baseline import BaselineError, digest, encoded
from extraction_workbench.config import canonical_sha256, load_profile
from extraction_workbench.contracts import Failure
from extraction_workbench.pipeline import PipelineRun
from extraction_workbench.provider_contracts import ROLES, UnitContractError, UnitDeclaration

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def saved(tmp_path, monkeypatch):
    monkeypatch.setattr(dev, "code_identity", lambda: "simulated-preparation-code")
    source, document, attempt, pages = snapshot(
        ["Invoice INV-1", "Vendor: <script>alert(1)</script>", "Total: 1.00"], words=False
    )
    raw = b"fabricated source; not parsed by a provider"
    source = source.model_copy(update={"content_sha256": digest(raw), "byte_count": len(raw)})
    document = document.model_copy(update={"source_sha256": source.content_sha256})
    failure = Failure(
        code="attempt_interrupted",
        message="Simulated baseline",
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
    attempt = attempt.model_copy(
        update={"state": "interrupted", "finished_at": attempt.started_at, "reason": failure}
    )
    result = PipelineRun(
        attempt=attempt, candidate=None, observations=pages, workers=(), artifacts=()
    )
    root = tmp_path / "frozen"
    hashes = {}

    def write(name, data):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        hashes[name] = digest(data)

    write(
        "source-inputs.json",
        encoded(
            [
                dict(
                    case_id="dev-001",
                    path="source.pdf",
                    sha256=source.content_sha256,
                    byte_count=source.byte_count,
                )
            ]
        ),
    )
    write(
        "cases/dev-001/ingestion.json",
        encoded(
            dict(source=source.model_dump(mode="json"), document=document.model_dump(mode="json"))
        ),
    )
    write("cases/dev-001/pipeline.json", result.model_dump_json().encode())
    data = encoded(
        dict(
            version="extract-audited-rules-batch-v1",
            files=hashes,
            intended_case_count=1,
            prediction_count=1,
            execution_complete=True,
            unpredicted_case_ids=[],
        )
    )
    (root / "READY.json").write_bytes(data)
    artifact = root / f"artifacts/objects/{source.artifact_id.hex}/data"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(raw)
    profile = load_profile(ROOT / "configs/extract-model.toml")
    cases = dev.load_run(root, digest(data))
    plan = dev.template(cases, digest(data), profile)
    regions = pages[0].regions
    declarations = tuple(
        UnitDeclaration(
            primary_page=1,
            kind=kind,
            groups=(tuple(r.region_id for r in group),),
            expected_roles=ROLES[kind],
            context_token_ids=(),
        )
        for kind, group in (("header", regions[:2]), ("totals", regions[2:]))
    )
    planned = plan.model_copy(
        update={
            "cases": (
                plan.cases[0].model_copy(update={"declarations": declarations, "unresolved": None}),
            )
        }
    )
    return dict(
        root=root, ready=digest(data), profile=profile, cases=cases, template=plan, plan=planned
    )


def test_unresolved_template_and_complete_plan_have_distinct_eligibility(saved):
    s = saved
    assert (
        dev.validate_plan(s["template"], s["cases"], s["ready"], s["profile"])[0]["model_eligible"]
        is False
    )
    outcome = dev.validate_plan(s["plan"], s["cases"], s["ready"], s["profile"])[0]
    assert outcome["model_eligible"] and outcome["unit_count"] == 2
    assert outcome["model_invoked"] is False and outcome["model_quality"] == "unmeasured"


@pytest.mark.parametrize(
    "fault",
    [
        "config",
        "ready",
        "source",
        "attempt",
        "observation",
        "case",
        "missing",
        "duplicate",
        "foreign_region",
        "context",
        "roles",
        "extra_answer",
        "limit",
    ],
)
def test_plan_tampering_and_incomplete_coverage_reject_before_inference(saved, fault):
    s = saved
    value = s["plan"].model_dump(mode="json")
    c = value["cases"][0]
    if fault == "config":
        value["configuration_sha256"] = "f" * 64
    elif fault == "ready":
        value["source_ready_sha256"] = "f" * 64
    elif fault == "source":
        c["source_sha256"] = "f" * 64
    elif fault == "attempt":
        c["source_attempt_id"] = str(uuid4())
    elif fault == "observation":
        c["observation_sha256"] = ["f" * 64]
    elif fault == "case":
        c["case_id"] = "dev-002"
    elif fault == "missing":
        c["declarations"].pop()
    elif fault == "duplicate":
        c["declarations"].append(c["declarations"][0])
    elif fault == "foreign_region":
        c["declarations"][0]["groups"] = [[str(uuid4())]]
    elif fault == "context":
        c["declarations"][0]["context_token_ids"] = [str(uuid4())]
    elif fault == "roles":
        c["declarations"][0]["expected_roles"] = ["printed_total"]
    elif fault == "extra_answer":
        c["declarations"][0]["value"] = "1.00"
    else:
        value["cases"] *= 13
    with pytest.raises((BaselineError, UnitContractError, ValueError)):
        plan = dev.SourcePlan.model_validate_json(encoded(value))
        dev.validate_plan(plan, s["cases"], s["ready"], s["profile"])


def test_plan_digest_is_sensitive_to_groups_and_unresolved_outcome(saved):
    assert canonical_sha256(saved["plan"]) != canonical_sha256(saved["template"])
    with pytest.raises(ValueError):
        dev.CaseDeclaration.model_validate_json(
            encoded({**saved["plan"].cases[0].model_dump(mode="json"), "unresolved": "not_grouped"})
        )


def test_catalog_is_fresh_hash_bound_inert_and_does_not_mutate_source(saved, tmp_path):
    s = saved
    before = {str(p): digest(p.read_bytes()) for p in s["root"].rglob("*") if p.is_file()}
    output = tmp_path / "catalog"
    receipt = dev.prepare(s["root"], s["ready"], s["profile"], output)
    assert receipt["version"] == "extract-source-catalog-v1" and receipt["eligible_count"] == 0
    assert receipt["model_request_count"] == 0 and receipt["visual_review"] == "unreviewed"
    html = (output / "index.html").read_text()
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert "UNASSIGNED" in html and "Original source" in html
    for name, sha in receipt["files"].items():
        assert digest((output / name).read_bytes()) == sha
    assert before == {str(p): digest(p.read_bytes()) for p in s["root"].rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError):
        dev.prepare(s["root"], s["ready"], s["profile"], output)


def test_prepared_plan_keeps_exact_source_and_declaration_ids(saved, tmp_path):
    s = saved
    output = tmp_path / "prepared"
    receipt = dev.prepare(s["root"], s["ready"], s["profile"], output, plan=s["plan"])
    assert receipt["version"] == "extract-source-prepared-v1" and receipt["eligible_count"] == 1
    assert receipt["source_plan_sha256"] == canonical_sha256(s["plan"])
    assert json.loads((output / "plan.json").read_bytes()) == s["plan"].model_dump(mode="json")


@pytest.mark.parametrize("fault", ["ready", "member", "artifact", "page", "count"])
def test_saved_source_integrity_rejects_corruption(saved, fault):
    s = saved
    root = s["root"]
    ready = s["ready"]
    if fault == "ready":
        (root / "READY.json").write_bytes(b"{}")
    elif fault == "member":
        (root / "cases/dev-001/pipeline.json").write_bytes(b"{}")
    elif fault == "artifact":
        next((root / "artifacts").rglob("data")).write_bytes(b"changed")
    else:
        receipt = json.loads((root / "READY.json").read_bytes())
        if fault == "count":
            receipt["intended_case_count"] = 2
        else:
            name = "cases/dev-001/pipeline.json"
            data = json.loads((root / name).read_bytes())
            data["observations"] = []
            payload = encoded(data)
            (root / name).write_bytes(payload)
            receipt["files"][name] = digest(payload)
        payload = encoded(receipt)
        (root / "READY.json").write_bytes(payload)
        ready = digest(payload)
    with pytest.raises((BaselineError, ValueError)):
        cases = dev.load_run(root, ready)
        for record in dev.artifacts(cases[0]).values():
            dev.artifact_bytes(root, record)
