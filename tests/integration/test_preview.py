"""Preview transport/presentation checks on independent disposable records and native inputs.

Interactive alignment/focus checks are separate live-browser evidence, not inferred from HTML.
"""

import copy
from html.parser import HTMLParser
from pathlib import Path
from uuid import uuid4

import pytest
from test_interfaces import client as client
from test_interfaces import pdf, upload, wait_result
from test_interfaces import workbench as workbench

from extraction_workbench.api import preview_context

ROOT = Path(__file__).resolve().parents[2]


class Tags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def process(client, data=None):
    doc = upload(client, data).json()["document"]["document_id"]
    response = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    )
    assert response.status_code == 202, response.text
    snapshot = wait_result(client, response.json()["attempt_id"])
    return doc, snapshot


def test_index_local_assets_and_no_inline_execution(client):
    response = client.get("/")
    assert response.status_code == 200
    tags = Tags(response.text).tags
    assert any(tag == "label" and attrs.get("for") == "upload-file" for tag, attrs in tags)
    assert any(tag == "input" and attrs.get("id") == "open-document" for tag, attrs in tags)
    scripts = [attrs for tag, attrs in tags if tag == "script"]
    assert scripts and all(a.get("src") == "/static/workbench.js" for a in scripts)
    assert not any(key.lower().startswith("on") for _, attrs in tags for key in attrs)
    for name, media in [("workbench.css", "text/css"), ("workbench.js", "javascript")]:
        asset = client.get("/static/" + name)
        assert asset.status_code == 200 and media in asset.headers["content-type"]
        assert asset.headers["x-content-type-options"] == "nosniff"
    assert client.get("/static/../../pyproject.toml").status_code == 404
    assert client.get("/static/not-allowed.js").status_code == 404
    csp = response.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "connect-src 'self'" in csp
    assert "unsafe-inline" not in csp and "unsafe-eval" not in csp


def test_received_view_does_not_start_attempt_and_filename_is_escaped(client, workbench):
    filename = '<script>alert("source")</script>.pdf'
    receipt = client.post("/api/documents", files={"file": (filename, pdf())}).json()
    doc = receipt["document"]["document_id"]
    response = client.get("/documents/" + doc)
    assert response.status_code == 200
    assert filename not in response.text
    assert "&lt;script&gt;" in response.text
    assert "No attempt yet" in response.text
    assert "Approval unavailable" in response.text
    assert workbench.journal.history(receipt["document"]["document_id"]) == ()


def test_unknown_document_html_and_foreign_attempt(client):
    response = client.get("/documents/" + str(uuid4()))
    assert response.status_code == 404 and "Document not found" in response.text
    doc, snapshot = process(client)
    other = upload(client).json()["document"]["document_id"]
    assert (
        client.get(f"/documents/{other}?attempt={snapshot['attempt']['attempt_id']}").status_code
        == 404
    )
    assert client.get("/documents/not-a-uuid").status_code == 422


def test_native_proposal_has_source_buttons_zero_and_no_approval_controls(client, tmp_path):
    doc, snapshot = process(client)
    response = client.get("/documents/" + doc)
    assert response.status_code == 200
    assert "Complete proposal" in response.text and "999.00" in response.text
    assert "0.00" in response.text
    tags = Tags(response.text).tags
    refs = [attrs for tag, attrs in tags if tag == "button" and "data-reference" in attrs]
    assert refs and all(a["data-reference"] in snapshot["evidence_references"] for a in refs)
    assert any(a.get("data-field-label") == "Document type" for a in refs)
    assert all("aria-label" in a for a in refs)
    assert not any(
        tag == "button" and attrs.get("data-action") in {"approve", "export", "recover", "commit"}
        for tag, attrs in tags
    )
    assert any(
        attrs.get("id") == "selection-status" and attrs.get("aria-live") == "polite"
        for _, attrs in tags
    )
    (tmp_path / "native-preview.html").write_text(response.text)


def test_failed_second_page_is_incomplete_without_candidate_fields(client):
    doc, snapshot = process(client, pdf(True))
    response = client.get("/documents/" + doc)
    assert "Incomplete" in response.text
    assert "Complete proposal" not in response.text
    assert "no_usable_text" in response.text
    assert "data-reference=" not in response.text
    assert len(snapshot["pages"]) == 2 and snapshot["candidate"] is None


def test_presentation_does_not_promote_failed_page_subset(client):
    _, snapshot = process(client)
    broken = copy.deepcopy(snapshot)
    broken["pages"][0]["state"] = "failed"
    view = preview_context(broken, 1)
    assert view["complete"] is False and view["fields"] == [] and view["rows"] == []
    assert view["outcome"] != "Complete proposal"
    assert not preview_context(snapshot, 2)["complete"]


def test_field_statuses_raw_text_duplicate_rows_and_multireferences(client):
    _, snapshot = process(client)
    candidate = snapshot["candidate"]
    candidate["printed_tax"].update(value=None, status="missing", raw_text=None, evidence=[])
    candidate["document_date"].update(value=None, status="ambiguous", raw_text="03/04/2026")
    candidate["vendor_name"].update(
        value=None, status="unreadable", raw_text="<img src=x onerror=alert(1)>"
    )
    candidate["line_items"].append(copy.deepcopy(candidate["line_items"][0]))
    candidate["line_items"][-1]["row_id"] = str(uuid4())
    candidate["line_items"][-1]["source_order"] = 1
    candidate["printed_total"]["evidence"].append(
        copy.deepcopy(candidate["document_number"]["evidence"][0])
    )
    view = preview_context(snapshot, 1)
    fields = {f["role"]: f for f in view["fields"]}
    assert fields["printed_tax"]["status"] == "missing" and fields["printed_tax"]["value"] is None
    assert fields["document_date"]["status"] == "ambiguous"
    assert fields["vendor_name"]["status"] == "unreadable"
    assert fields["vendor_name"]["raw_text"] == "<img src=x onerror=alert(1)>"
    assert len(fields["printed_total"]["references"]) == 2
    assert len(view["rows"]) == 2 and view["rows"][0]["row_id"] != view["rows"][1]["row_id"]


def test_html_routes_preserve_security_and_write_nonce(client):
    assert client.get("/", headers={"origin": "https://evil.test"}).status_code == 403
    assert client.get("/", headers={"host": "evil.test"}).status_code == 403
    client.headers.pop("x-workbench-nonce")
    assert upload(client).status_code == 403
    assert client.post("/api/approve").status_code == 403


@pytest.mark.parametrize("state", ["running", "interrupted"])
def test_live_state_view_never_displays_a_saved_candidate_as_complete(
    client, workbench, monkeypatch, state
):
    doc, snapshot = process(client)
    view = copy.deepcopy(snapshot)
    view["attempt"]["state"] = state
    if state == "running":
        view["attempt"]["finished_at"] = None
    # Deliberately contradictory response tests the view guard, not stored extraction validity.
    monkeypatch.setattr(workbench, "inspect_attempt", lambda _: view)
    response = client.get("/documents/" + doc)
    assert response.status_code == 200
    assert ("Processing" if state == "running" else "Incomplete") in response.text
    assert "Complete proposal" not in response.text and "data-reference=" not in response.text


def test_status_and_source_markup_escape_in_html(client, workbench, monkeypatch):
    doc, snapshot = process(client)
    view = copy.deepcopy(snapshot)
    field = view["candidate"]["vendor_name"]
    field.update(value=None, status="unreadable", raw_text="<img src=x onerror=alert(1)>")
    view["candidate"]["document_date"].update(value=None, status="ambiguous", raw_text="03/04/2026")
    view["candidate"]["printed_tax"].update(
        value=None, status="missing", raw_text=None, evidence=[]
    )
    monkeypatch.setattr(workbench, "inspect_attempt", lambda _: view)
    response = client.get("/documents/" + doc)
    assert "<img src=x onerror=alert(1)>" not in response.text
    assert "&lt;img src=x onerror=alert(1)&gt;" in response.text
    assert all(status in response.text for status in ["unreadable", "ambiguous", "missing"])
    assert "No value proposed" in response.text


def test_polling_across_candidate_commit_keeps_success_inspectable(client, workbench, monkeypatch):
    import threading

    before_commit = threading.Event()
    release = threading.Event()
    committed = threading.Event()
    publish = workbench.journal.publish
    candidate_read = workbench.journal.get_candidate

    def controlled_publish(*args, **kwargs):
        before_commit.set()
        assert release.wait(8), "controlled read did not release its owned publication"
        result = publish(*args, **kwargs)
        committed.set()
        return result

    monkeypatch.setattr(workbench.journal, "publish", controlled_publish)
    doc = upload(client).json()["document"]["document_id"]
    identity = client.post(
        f"/api/documents/{doc}/attempts", json={"profile_id": "extract-rules-v1"}
    ).json()["attempt_id"]
    try:
        assert before_commit.wait(8), "owned native attempt did not reach publication"

        def read_after_commit(key):
            # inspect_attempt has already read the old running record at this boundary.
            release.set()
            assert committed.wait(8), "owned publication did not finish"
            return candidate_read(key)

        monkeypatch.setattr(workbench.journal, "get_candidate", read_after_commit)
        response = client.get("/api/attempts/" + identity)
        assert response.status_code == 200, response.text
        assert response.json()["attempt"]["state"] == "succeeded"
        assert response.json()["candidate"] is not None
    finally:
        release.set()


def test_genuine_candidate_state_inconsistency_is_still_rejected(client, workbench, monkeypatch):
    import json

    from extraction_workbench.contracts import Attempt

    _, snapshot = process(client)
    stale = Attempt.model_validate_json(
        json.dumps({**snapshot["attempt"], "state": "running", "finished_at": None})
    )
    monkeypatch.setattr(workbench.journal, "get_attempt", lambda _: stale)
    response = client.get("/api/attempts/" + snapshot["attempt"]["attempt_id"])
    assert response.status_code == 503
    assert response.json()["code"] == "invalid_saved_candidate"
    assert "candidate" not in response.json()
