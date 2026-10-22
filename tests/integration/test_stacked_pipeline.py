"""Opt-in native layout on disposable storage and owned workers; no corpus/providers."""

import io
import json
import threading
from pathlib import Path
from uuid import UUID

import pytest
from reportlab.pdfgen import canvas
from test_interfaces import PausedWorker, pdf
from test_interfaces import workbench as workbench

from extraction_workbench.cli import main
from extraction_workbench.pipeline import NativePipeline, StackedNativePipeline


def stacked_pdf(*, second_invoice=False, blank_second=False):
    stream = io.BytesIO()
    doc = canvas.Canvas(stream, pagesize=(600, 800), invariant=1)
    doc.setFont("Helvetica", 10)
    positions = [
        ("Invoice", 420, 770),
        ("Beacon Hardware Partners", 30, 770),
        ("Document no.", 30, 730),
        ("INV-84", 30, 714),
        ("Date", 30, 680),
        ("03/04/2026", 30, 664),
        ("Currency", 240, 680),
        ("USD", 240, 664),
        ("Description", 30, 610),
        ("Qty", 270, 610),
        ("Unit Price", 350, 610),
        ("Amount", 470, 610),
        ("Steel washer", 30, 580),
        ("2", 280, 580),
        ("4.00", 370, 580),
        ("8.00", 490, 580),
        ("Steel washer", 30, 550),
        ("2", 280, 550),
        ("4.00", 370, 550),
        ("8.00", 490, 550),
        ("Subtotal", 300, 510),
        ("16.00", 420, 510),
        ("Tax", 300, 480),
        ("0.00", 420, 480),
        ("Total", 300, 450),
        ("999.00", 420, 450),
        ("Keep this purchasing record", 30, 410),
    ]
    if second_invoice:
        positions += [("Invoice INV-999", 30, 380)]
    for text, x, y in positions:
        doc.drawString(x, y, text)
    doc.showPage()
    if blank_second:
        doc.showPage()
    doc.save()
    return stream.getvalue()


def process_args(workbench, doc_id, *extras):
    return [
        "process",
        "--document",
        str(doc_id),
        "--config",
        str(Path(__file__).resolve().parents[2] / "configs/extract-rules.toml"),
        "--database",
        str(workbench.database),
        "--artifacts",
        str(workbench.artifact_root),
        *extras,
    ]


def test_cli_opt_in_is_versioned_and_retains_the_legacy_failed_attempt(workbench, capsys):
    accepted = workbench.ingest((stacked_pdf(),), "printed-layout.pdf")
    args = process_args(workbench, accepted.document.document_id)
    assert main(args) == 1
    legacy = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert legacy["candidate"] is None
    assert (
        main(
            args + ["--native-layout", "stacked-v1", "--retry-of", legacy["attempt"]["attempt_id"]]
        )
        == 0
    )
    output = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert output["attempt"]["retry_of_attempt_id"] == legacy["attempt"]["attempt_id"]
    assert output["attempt"]["attempt_id"] != legacy["attempt"]["attempt_id"]
    assert output["approval_available"] is False and output["proposal_only"] is True
    candidate = output["candidate"]
    assert candidate["vendor_name"]["value"] == "Beacon Hardware Partners"
    assert candidate["printed_total"]["value"] == "999.00"
    assert candidate["printed_tax"]["value"] == "0.00"
    assert candidate["document_date"]["status"] == "ambiguous"
    assert len(candidate["line_items"]) == 2
    assert all(w["returncode"] == 0 and w["reaped"] for w in output["workers"])
    versions = output["attempt"]["version_manifest"]["identities"]
    code = next(v for v in versions if v["component"] == "code")["version"]
    assert code == (
        "extract-stacked-native-pipeline-v1/extract-owned-stacked-rules-worker-v1/"
        "extract-stacked-native-rules-v1/extract-boundary-label-pair-v3"
    )
    assert workbench.journal.get_attempt(UUID(legacy["attempt"]["attempt_id"])).state == "failed"


def test_api_service_default_is_legacy_and_inline_cli_still_works(workbench, capsys):
    assert type(workbench.pipeline) is NativePipeline
    accepted = workbench.ingest((pdf(),), "control.pdf")
    assert main(process_args(workbench, accepted.document.document_id)) == 0
    output = json.loads(capsys.readouterr().out.splitlines()[-1])
    code = next(
        v for v in output["attempt"]["version_manifest"]["identities"] if v["component"] == "code"
    )
    assert "extract-stacked" not in code["version"]
    assert output["candidate"]["printed_total"]["value"] == "999.00"


@pytest.mark.parametrize("kwargs", [{"second_invoice": True}, {"blank_second": True}])
def test_opt_in_does_not_hide_bundle_or_missing_page(workbench, capsys, kwargs):
    accepted = workbench.ingest((stacked_pdf(**kwargs),), "reject.pdf")
    assert (
        main(
            process_args(workbench, accepted.document.document_id, "--native-layout", "stacked-v1")
        )
        == 1
    )
    output = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert output["candidate"] is None
    assert output["attempt"]["state"] == "failed"


def test_invalid_selector_rejected_before_storage(tmp_path, capsys):
    database = tmp_path / "missing.sqlite"
    assert (
        main(
            [
                "process",
                "--document",
                "e5ff8334-f235-4d52-be59-79897ce6c215",
                "--config",
                str(tmp_path / "missing.toml"),
                "--database",
                str(database),
                "--native-layout",
                "automatic",
            ]
        )
        == 2
    )
    assert not database.exists()
    capsys.readouterr()


def test_owned_helper_cancellation_in_opt_in_pipeline(workbench, tmp_path):
    accepted = workbench.ingest((stacked_pdf(),), "cancel.pdf")
    cancelled = threading.Event()
    pipeline = StackedNativePipeline(
        workbench.journal, workbench.files, worker=PausedWorker(tmp_path / "started")
    )
    timer = threading.Timer(0.5, cancelled.set)
    timer.start()
    try:
        result = pipeline.process(
            accepted.document.document_id, workbench.default_profile, cancelled=cancelled
        )
    finally:
        timer.cancel()
        timer.join()
    assert result.attempt.state == "interrupted" and result.candidate is None
    assert result.workers and all(w.reaped for w in result.workers)


@pytest.mark.parametrize("component", ["rules", "boundary"])
def test_selected_policy_cannot_accept_a_mismatched_worker_reply(workbench, component):
    from extraction_workbench.worker import OwnedWorker, RulesReply, StackedRulesRequest

    class MismatchedReply(OwnedWorker):
        def run(self, request, **kwargs):
            reply, receipt = super().run(request, **kwargs)
            if isinstance(request, StackedRulesRequest) and isinstance(reply, RulesReply):
                if component == "rules":
                    result = reply.result.model_copy(
                        update={"rules_version": "extract-native-rules-v2"}
                    )
                else:
                    boundary = reply.result.boundary.model_copy(
                        update={"policy_version": "extract-boundary-v1"}
                    )
                    result = reply.result.model_copy(update={"boundary": boundary})
                reply = reply.model_copy(update={"result": result})
            return reply, receipt

    accepted = workbench.ingest((stacked_pdf(),), "policy.pdf")
    pipeline = StackedNativePipeline(workbench.journal, workbench.files, worker=MismatchedReply())
    result = pipeline.process(accepted.document.document_id, workbench.default_profile)
    assert result.candidate is None and result.attempt.state == "failed"
    assert result.attempt.reason.code == "invalid_worker_response"
