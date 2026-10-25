"""Simulated LLM through actual native workers, publication and browser evidence endpoints."""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import text
from test_interfaces import ORIGIN, pdf, wait_result
from test_interfaces import workbench as workbench

from extraction_workbench.api import create_app
from extraction_workbench.config import load_profile
from extraction_workbench.document_llm import output_schema
from extraction_workbench.llm_pipeline import LiveLLMPipeline
from extraction_workbench.provider_contracts import encoded, sha
from extraction_workbench.worker import (
    DocumentLLMReply,
    DocumentLLMRequest,
    OwnedWorker,
    WorkerError,
    WorkerReceipt,
)

ROOT = Path(__file__).resolve().parents[2]


class ModelWorker(OwnedWorker):
    def __init__(self, fault=None):
        super().__init__()
        self.requests = []
        self.fault = fault

    def run(self, request, **kwargs):
        if not isinstance(request, DocumentLLMRequest):
            return super().run(request, **kwargs)
        self.requests.append(request)
        if self.fault == "crash":
            raise WorkerError("worker_crashed")
        evidence = request.evidence

        def quote(value, occurrence=0):
            matches = [e for e in evidence if value == e["text"]]
            item = matches[min(occurrence, len(matches) - 1)] if matches else None
            if item is None:
                item = next(e for e in evidence if value in (e["text"] or ""))
            matches = [
                e
                for e in evidence
                if e["page"] == item["page"]
                and e["text"] is not None
                and e["text"].count(value) == 1
            ]
            return {"page": item["page"], "text": value, "occurrence": matches.index(item) + 1}

        def field(value, occurrence=0):
            return (
                {
                    "status": "extracted",
                    "quotes": (
                        [quote(value, occurrence)]
                        if any(value in (e["text"] or "") for e in evidence)
                        else [quote(part, occurrence) for part in value.split()]
                    ),
                }
                if value is not None
                else {"status": "missing", "quotes": []}
            )

        row = dict(
            description=field("Steel bolt"),
            quantity=field("2"),
            unit_price=field("10.00"),
            printed_line_total=field("20.00"),
        )
        answer = dict(
            document_type="invoice",
            document_type_quotes=[quote("Invoice")],
            pages_read=sorted({e["page"] for e in evidence}),
            fields=dict(
                vendor_name=field("Interface Tools"),
                document_number=field("INV-301"),
                document_date=field("2026-10-19"),
                currency=field("USD"),
                printed_subtotal=field("20.00"),
                printed_tax=field("0.00"),
                printed_total=field("999.00"),
            ),
            line_items=[row],
        )
        if self.fault == "genuine_duplicates":
            answer["line_items"].append(
                dict(
                    description=field("Steel bolt", 1),
                    quantity=field("2", 1),
                    unit_price=field("10.00", 1),
                    printed_line_total=field("20.00", 1),
                )
            )
        if self.fault == "duplicated_anchor":
            answer["line_items"].append(row)
        if self.fault == "null_extracted":
            answer["fields"]["printed_total"]["quotes"][0]["text"] = None
        if self.fault == "missing_with_quote":
            answer["fields"]["printed_tax"]["status"] = "missing"
        if self.fault == "foreign":
            answer["fields"]["printed_total"]["quotes"][0]["page"] = 10
        if self.fault == "invented":
            answer["fields"]["printed_total"]["quotes"][0]["text"] = "12345.67"
        if self.fault == "coverage":
            answer["pages_read"] = [2]
        if self.fault in {"unsupported", "multiple_documents"}:
            answer["document_type"] = self.fault
        if self.fault == "shape":
            del answer["fields"]["printed_tax"]
        if self.fault == "unknown_key":
            answer["approved"] = True
        if self.fault == "uncertain":
            answer["fields"]["printed_tax"]["status"] = "ambiguous"
        result = dict(
            request={"model": request.profile.model.model_tag, "prompt": "simulated"},
            response=encoded(answer),
            prompt_sha256=sha("simulated"),
            schema_sha256=sha(encoded(output_schema([e["id"] for e in evidence]))),
            error_code="model_timeout" if self.fault == "timeout" else None,
            finish_reason="stop",
            usage=dict(input_tokens=100, output_tokens=200),
            duration=0.01,
        )
        return DocumentLLMReply(kind="document_llm", result=result), WorkerReceipt(
            pid=123,
            returncode=0,
            elapsed_seconds=0.01,
            output_bytes=len(encoded(result)),
            terminated=False,
            reaped=True,
        )


def setup(workbench, fault=None):
    profile = load_profile(ROOT / "configs/extract-live-model.toml")
    workbench.profiles = {profile.profile_id: profile}
    workbench.default_profile = profile
    worker = ModelWorker(fault)

    def simulated_preparer(profile, evidence):
        return dict(
            request={"model": profile.model.model_tag, "prompt": "simulated"},
            prompt_sha256=sha("simulated"),
            schema_sha256=sha(encoded(output_schema([e["id"] for e in evidence]))),
        )

    workbench.pipeline = LiveLLMPipeline(
        workbench.journal, workbench.files, worker=worker, preparer=simulated_preparer
    )
    return profile, worker


def test_browser_model_path_publishes_calls_and_resolves_highlights(workbench):
    profile, worker = setup(workbench)
    with TestClient(create_app(workbench, nonce="test", port=8001), base_url=ORIGIN) as client:
        client.headers.update({"origin": ORIGIN, "x-workbench-nonce": "test"})
        report = client.get("/api/capabilities").json()
        assert report["llm_enabled"] and report["processing_mode"] == "local-llm"
        assert "Local Qwen" in client.get("/").text
        doc = client.post("/api/documents", files={"file": ("invoice.pdf", pdf())}).json()[
            "document"
        ]["document_id"]
        started = client.post(
            f"/api/documents/{doc}/attempts", json={"profile_id": profile.profile_id}
        )
        assert started.status_code == 202, started.text
        result = wait_result(client, started.json()["attempt_id"])
        assert result["attempt"]["state"] == "succeeded", result["attempt"]["reason"]
        candidate = result["candidate"]
        assert candidate["printed_total"]["value"] == "999.00"  # no arithmetic correction
        assert len(candidate["line_items"]) == 1
        assert len(worker.requests) == 1
        assert candidate["proposal_only"] and result["approval_available"] is False
        for ref_id in result["evidence_references"]:
            response = client.get(
                f"/api/attempts/{result['attempt']['attempt_id']}/evidence/{ref_id}"
            )
            assert response.status_code == 200, response.text
        with workbench.journal.engine.connect() as connection:
            assert connection.execute(text("SELECT count(*) FROM model_calls")).scalar() == 1
        assert result["units"][0]["kind"] == "document"


@pytest.mark.parametrize(
    "fault,code",
    [
        ("foreign", "invalid_evidence"),
        ("invented", "invalid_evidence"),
        ("coverage", "incomplete_source_coverage"),
        ("unsupported", "unclassifiable_document"),
        ("multiple_documents", "multiple_documents"),
        ("shape", "invalid_model_output"),
        ("unknown_key", "invalid_model_output"),
        ("timeout", "model_timeout"),
        ("crash", "worker_crashed"),
        ("duplicated_anchor", "invalid_evidence"),
        ("null_extracted", "invalid_model_output"),
        ("missing_with_quote", "invalid_evidence"),
    ],
)
def test_failed_model_output_never_falls_back_to_rules(workbench, fault, code):
    profile, worker = setup(workbench, fault)
    doc = workbench.ingest((pdf(),), "invoice.pdf").document
    result = workbench.process(doc.document_id, profile)
    assert result.attempt.state == "failed"
    assert result.attempt.reason.code == code
    assert result.candidate is None
    assert len(worker.requests) == 1
    snapshot = workbench.inspect_attempt(result.attempt.attempt_id)
    assert snapshot["units"][0]["state"] == "failed"
    assert snapshot["artifact_ids"]


def test_explicit_uncertainty_does_not_turn_into_zero_tax(workbench):
    profile, _ = setup(workbench, "uncertain")
    doc = workbench.ingest((pdf(),), "invoice.pdf").document
    result = workbench.process(doc.document_id, profile)
    assert result.attempt.state == "succeeded", result
    assert result.candidate.printed_tax.status == "ambiguous"
    assert result.candidate.printed_tax.value is None


def multipage_pdf(pages=1, duplicate_rows=False):
    stream = io.BytesIO()
    doc = Canvas(stream, pagesize=(600, 800), invariant=1)
    for _ in range(pages):
        doc.setFont("Helvetica", 10)
        for n, value in enumerate(
            [
                "Invoice INV-301",
                "Vendor: Interface Tools",
                "Date: 2026-10-19",
                "Currency: USD",
                "Subtotal: 20.00",
                "Tax: 0.00",
                "Total: 999.00",
            ]
        ):
            doc.drawString(40, 760 - 25 * n, value)
        for y in [510, 480] if duplicate_rows else [510]:
            for value, x in [("Steel bolt", 40), ("2", 310), ("10.00", 400), ("20.00", 500)]:
                doc.drawString(x, y, value)
        doc.showPage()
    doc.save()
    return stream.getvalue()


def test_document_unit_covers_four_pages_without_manual_segmentation(workbench):
    profile, worker = setup(workbench)
    doc = workbench.ingest((multipage_pdf(4),), "four-pages.pdf").document
    result = workbench.process(doc.document_id, profile)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert len(result.observations) == 4
    assert {e["page"] for e in worker.requests[0].evidence} == {1, 2, 3, 4}
    assert all(ref.page_number in {1, 2, 3, 4} for ref in result.candidate.all_evidence())


def test_identical_items_at_different_source_positions_remain_two_rows(workbench):
    profile, _ = setup(workbench, "genuine_duplicates")
    doc = workbench.ingest((multipage_pdf(duplicate_rows=True),), "two-items.pdf").document
    result = workbench.process(doc.document_id, profile)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert len(result.candidate.line_items) == 2
    first, second = result.candidate.line_items
    assert first.description.value == second.description.value == "Steel bolt"
    assert first.description.evidence != second.description.evidence


def test_request_and_failed_call_survive_worker_crash(workbench):
    profile, _ = setup(workbench, "crash")
    doc = workbench.ingest((pdf(),), "invoice.pdf").document
    result = workbench.process(doc.document_id, profile)
    assert result.attempt.state == "failed"
    with workbench.journal.engine.connect() as connection:
        import json

        call = json.loads(connection.execute(text("SELECT record FROM model_calls")).scalar_one())
        assert call["error"]["code"] == "worker_crashed"
        assert call["usage"]["input_tokens"] is None
        assert call["response_artifact_id"] is None
        artifact = json.loads(
            connection.execute(
                text("SELECT record FROM artifacts WHERE artifact_id=:id"),
                {"id": call["request_artifact_id"]},
            ).scalar_one()
        )
        assert artifact["kind"] == "model_request"
