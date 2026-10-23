"""Source-backed Swedish invoice extension through the local browser pipeline."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from test_audited_baseline import context as context
from test_interfaces import wait_result

from extraction_workbench.api import Workbench, create_app
from extraction_workbench.pipeline import RobustAuditedRoutedPipeline


def swedish_invoice(
    *,
    second_number: str = "6082236021",
    heading: str = "FAKTURA",
    date_text: str = "01 oktober 2026",
    row_amount: str = "100,00",
) -> bytes:
    output = io.BytesIO()
    pdf = Canvas(output, pagesize=(600, 800), invariant=1)
    pdf.setFont("Helvetica", 10)
    for text, x, y in (
        (heading, 30, 760),
        ("Fakturanummer", 30, 725),
        ("6082236021", 165, 725),
        ("Fakturadatum", 30, 690),
        (date_text, 165, 690),
        ("Summa att betala (Varav moms 20,00 kr)", 30, 650),
        ("100,00 kronor", 390, 650),
        ("Exempel AB", 30, 590),
        ("Org: 123456-7890", 165, 590),
    ):
        pdf.drawString(x, y, text)
    pdf.showPage()
    for text, x, y in (
        ("SAMMANDRAG", 30, 760),
        ("Fakturanummer", 165, 725),
        (second_number, 165, 690),
        ("Summa att betala", 30, 650),
        ("100,00", 350, 650),
        ("Varav moms 25,00% underlag exkl. moms 80,00 kr", 30, 610),
        ("Tjänst", 30, 560),
        ("Summa inkl. moms", 350, 560),
        ("Tjänst A", 30, 530),
        (row_amount, 350, 530),
    ):
        pdf.drawString(x, y, text)
    pdf.showPage()
    pdf.save()
    return output.getvalue()


def process(context, data: bytes):
    profile, audit, journal, files, _ = context
    with Workbench(Path(journal.engine.url.database), files.root, (profile,)) as service:
        service.pipeline = RobustAuditedRoutedPipeline(service.journal, service.files, audit=audit)
        with TestClient(
            create_app(service, port=8001, nonce="sv-test"), base_url="http://127.0.0.1:8001"
        ) as client:
            client.headers.update(
                {"origin": "http://127.0.0.1:8001", "x-workbench-nonce": "sv-test"}
            )
            receipt = client.post("/api/documents", files={"file": ("invoice.pdf", data)})
            assert receipt.status_code == 201, receipt.text
            document_id = receipt.json()["document"]["document_id"]
            started = client.post(
                f"/api/documents/{document_id}/attempts", json={"profile_id": profile.profile_id}
            )
            assert started.status_code == 202, started.text
            return wait_result(client, started.json()["attempt_id"])


def test_two_page_swedish_invoice_proposes_evidenced_fields_and_rows(context):
    result = process(context, swedish_invoice())
    assert result["attempt"]["state"] == "succeeded", result["attempt"]["reason"]
    proposal = result["candidate"]
    assert proposal["document_type"] == "invoice"
    assert [
        proposal[name]["value"]
        for name in (
            "vendor_name",
            "document_number",
            "document_date",
            "currency",
            "printed_subtotal",
            "printed_tax",
            "printed_total",
        )
    ] == ["Exempel AB", "6082236021", "2026-10-01", "SEK", "80.00", "20.00", "100.00"]
    assert len(proposal["line_items"]) == 1
    row = proposal["line_items"][0]
    assert row["description"]["value"] == "Tjänst A"
    assert row["printed_line_total"]["value"] == "100.00"
    assert row["quantity"]["status"] == row["unit_price"]["status"] == "missing"
    assert all(
        proposal[name]["evidence"]
        for name in (
            "vendor_name",
            "document_number",
            "document_date",
            "currency",
            "printed_subtotal",
            "printed_tax",
            "printed_total",
        )
    )


def test_conflicting_page_identity_is_rejected(context):
    result = process(context, swedish_invoice(second_number="6082236022"))
    assert result["attempt"]["state"] == "failed"
    assert result["attempt"]["reason"]["code"] == "multiple_documents"
    assert result["candidate"] is None


def test_receipt_heading_does_not_enter_swedish_invoice_path(context):
    result = process(context, swedish_invoice(heading="KVITTO"))
    assert result["attempt"]["state"] == "failed"
    assert result["attempt"]["reason"]["code"] == "unclassifiable_document"
    assert result["candidate"] is None


def test_unknown_swedish_month_stays_failed(context):
    result = process(context, swedish_invoice(date_text="01 fictober 2026"))
    assert result["attempt"]["state"] == "failed"
    assert result["attempt"]["reason"]["code"] == "unsupported_swedish_date"
    assert result["candidate"] is None


def test_unreadable_row_amount_cannot_be_silently_dropped(context):
    result = process(context, swedish_invoice(row_amount="unreadable"))
    assert result["attempt"]["state"] == "failed"
    assert result["attempt"]["reason"]["code"] == "unsupported_swedish_row"
    assert result["candidate"] is None
