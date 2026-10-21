"""Simulated model mapping on saved synthetic observations; no real extraction-quality claim."""

import hashlib
import time
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from extraction_workbench.adapters.ollama import (
    ModelError,
    ModelIdentity,
    ModelTransport,
    boundary_checks,
    compatibility_probe,
    prepare_call,
)
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import (
    Attempt,
    CanonicalBox,
    Document,
    PageGeometry,
    PageObservation,
    Point,
    RoutingSignals,
    SourceObject,
    SourceRegion,
)
from extraction_workbench.pipeline import ModelMappingStage
from extraction_workbench.provider_contracts import ROLES, UnitDeclaration, encoded
from extraction_workbench.storage import Journal, journal_engine
from extraction_workbench.worker import WorkerReceipt

ROOT = Path(__file__).resolve().parents[2]


class Counter:
    identity_sha256 = "a" * 64
    template_sha256 = "b" * 64

    def count(self, text):
        return len(text.split())

    def wrap(self, text):
        return "<user> " + text + " </user> <assistant>"


class Provider:
    """Independent fixed synthetic answers, with real host preparation/transport/parser."""

    def __init__(self, profile, *, fault=None, at=0):
        self.fault, self.at, self.calls = fault, at, []
        self.identity = ModelIdentity(
            adapter_version="extract-local-model-v1",
            configuration_sha256=profile.configuration_sha256,
            model_tag=profile.model.model_tag,
            model_digest=profile.model.model_digest,
            runtime_version=profile.model.expected_runtime_version,
            metadata_sha256="c" * 64,
            server_template_sha256="d" * 64,
            counting_sha256=Counter.identity_sha256,
            wrapper_template_sha256=Counter.template_sha256,
            backend_extra_tokens=0,
        )
        self.receipt = WorkerReceipt(
            pid=123456,
            returncode=0,
            elapsed_seconds=0.01,
            output_bytes=1,
            terminated=False,
            reaped=True,
        )

    def inspect(self, profile, **kwargs):
        return dict(
            result=self.identity.model_dump(mode="json"),
            receipt=self.receipt.model_dump(mode="json"),
            events=[],
        )

    def invoke(self, request):
        return dict(
            result=boundary_checks(
                request.profile, Counter(), self.identity, prompt_revision=request.prompt_revision
            ),
            receipt=self.receipt.model_dump(mode="json"),
            events=[],
        )

    def run_unit(self, profile, unit, **kwargs):
        call = prepare_call(
            unit,
            profile,
            Counter(),
            self.identity,
            repair_output=kwargs.get("repair_output"),
            repair_kind=kwargs.get("repair_kind"),
            prompt_revision=kwargs.get("prompt_revision", "v1"),
        )
        self.calls.append((unit, kwargs, call))
        events = [
            dict(event="prepared", call=call.model_dump(mode="json")),
            dict(event="generation_started"),
        ]
        if kwargs.get("cancel_on_started"):
            raise ModelError(
                "model_cancelled",
                receipt=self.receipt.model_copy(update={"returncode": -15, "terminated": True}),
                events=events,
            )
        values = dict(
            vendor_name="ACME",
            document_number="INV-26",
            document_date="2026-10-21",
            currency="USD",
            description="Bolt",
            quantity="2",
            unit_price="3.00",
            printed_line_total="6.00",
            printed_subtotal="6.00",
            printed_tax="0.00",
            printed_total="6.00",
        )

        def fields(group=None):
            allowed = None if group is None else set(unit.content.groups[group])
            result = []
            for role in unit.unit.expected_roles:
                value = values[role]
                if role == "vendor_name" and any(
                    e.text == "Vendor: OTHER" for e in unit.content.evidence
                ):
                    value = "OTHER"
                match = next(
                    (
                        e
                        for e in unit.content.evidence
                        if (allowed is None or e.region_id in allowed)
                        and value in (e.text or "")
                        and (role != "printed_total" or (e.text or "").startswith("Total:"))
                    ),
                    None,
                )
                result.append(
                    dict(
                        role=role,
                        status="extracted" if match else "missing",
                        quotes=[dict(id=match.handle, text=value)] if match else [],
                    )
                )
            return result

        raw = (
            dict(fields=fields(), rows=[])
            if unit.unit.kind != "table"
            else dict(
                fields=[],
                rows=[dict(group=n, fields=fields(n)) for n in range(len(unit.content.groups))],
            )
        )
        fault = self.fault if len(self.calls) == self.at else None
        if self.fault == "persistent_syntax":
            fault = "syntax"
        if fault == "schema":
            raw = {"rows": []}
        if fault == "missing_group":
            raw["rows"].pop()
        if fault == "duplicate_group":
            raw["rows"].insert(0, raw["rows"][0])
        if fault == "missing_role":
            raw["fields"].pop()
        if fault == "ambiguous":
            raw["fields"][0]["status"] = "ambiguous"
        if fault == "unreadable":
            raw["fields"][0]["status"] = "unreadable"
            raw["fields"][0]["quotes"][0]["text"] = None
        if fault == "conflict":
            raw["fields"][0]["quotes"].append(
                dict(id=raw["fields"][0]["quotes"][0]["id"], text="OTHER")
            )
        if fault == "fragments":
            raw["fields"][0]["quotes"].append(
                dict(id=raw["fields"][0]["quotes"][0]["id"], text="Tools")
            )
        if fault == "foreign":
            (raw["fields"] or raw["rows"][0]["fields"])[0]["quotes"][0]["id"] = "foreign"
        if fault == "wrong_valid":
            raw["fields"][0]["quotes"][0]["text"] = "Vendor"
        if fault == "timeout":
            raise ModelError("model_timeout", receipt=self.receipt, events=events)
        body = dict(
            model=self.identity.model_tag,
            response="{" if fault == "syntax" else encoded(raw),
            done=True,
            done_reason="length" if fault == "truncated" else "stop",
            prompt_eval_count=call.sent_prompt_tokens,
            eval_count=None if fault == "usage" else 12,
        )
        transport = httpx.MockTransport(
            lambda _: httpx.Response(200, content=encoded(body).encode() + b"\n")
        )
        with ModelTransport(profile, transport=transport) as client:
            generated = client.generate(call, deadline=time.monotonic() + 5)
        return dict(
            result=dict(
                call=call.model_dump(mode="json"), generation=generated.model_dump(mode="json")
            ),
            receipt=self.receipt.model_dump(mode="json"),
            events=events,
        )


@pytest.fixture
def context(tmp_path, request):
    variant = getattr(request, "param", {})
    profile = load_profile(ROOT / "configs/extract-model.toml")
    engine = journal_engine(tmp_path / "journal.sqlite")
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    journal = Journal(engine)
    with ArtifactStore(tmp_path / "files", create=True) as files:
        proof = tmp_path / "compatibility"
        provider = Provider(profile)
        receipt = compatibility_probe(
            profile,
            proof,
            probe=provider,
            prompt_revision="quotes-v3",
            source_revision="labelled-table-v2",
        )
        assert receipt["status"] == "passed", receipt["error_code"]
        provider.calls.clear()
        stage = ModelMappingStage(
            journal,
            files,
            compatibility_root=proof,
            compatibility_source_revision="labelled-table-v2",
            identity=provider.identity,
            probe=provider,
        )
        original = b"synthetic saved-observation source"
        artifact = files.put(
            (original,), kind="original", media_type="application/pdf", max_bytes=100
        )
        source = SourceObject(
            content_sha256=hashlib.sha256(original).hexdigest(),
            byte_count=len(original),
            detected_media_type="application/pdf",
            artifact_id=artifact.artifact_id,
            page_count=1,
        )
        document = Document(
            document_id=uuid4(),
            source_sha256=source.content_sha256,
            original_filename="inert.pdf",
            created_at=datetime.now(UTC),
        )
        journal.add_document(source, document, artifact, verify=lambda _: original)
        attempt = Attempt(
            attempt_id=uuid4(),
            document_id=document.document_id,
            retry_of_attempt_id=None,
            profile_id=profile.profile_id,
            configuration_sha256=profile.configuration_sha256,
            version_manifest=stage.version_manifest(profile),
            state="created",
            started_at=None,
            finished_at=None,
            reason=None,
        )
        journal.create_attempt(attempt)
        attempt = attempt.model_copy(update={"state": "running", "started_at": datetime.now(UTC)})
        journal.update_attempt(attempt)
        oid = uuid4()
        lines = [
            "Invoice INV-26",
            "Vendor: ACME",
            "Date: 2026-10-21",
            "Currency: USD",
            "Bolt 2 3.00 6.00",
            "Bolt 2 3.00 6.00",
            "Subtotal: 6.00",
            "Tax: 0.00",
            "Total: 6.00",
        ]
        if variant.get("long_unit"):
            lines[1] += " fragment" * 2100
        if variant.get("tax_missing"):
            lines[7] = "Tax absent"
        if variant.get("conflict"):
            lines.insert(4, "Vendor: OTHER")
        if variant.get("fragments"):
            lines[1] = "Vendor: ACME Tools"
        regions = tuple(
            SourceRegion(
                region_id=uuid4(),
                observation_id=oid,
                text=line,
                recognition_score=None,
                raw_polygon=(
                    Point(x=20.0, y=float(20 + n * 30)),
                    Point(x=420.0, y=float(20 + n * 30)),
                    Point(x=420.0, y=float(40 + n * 30)),
                    Point(x=20.0, y=float(40 + n * 30)),
                ),
                canonical_bbox=CanonicalBox(
                    x0=0.04, y0=(20 + n * 30) / 500, x1=0.84, y1=(40 + n * 30) / 500
                ),
            )
            for n, line in enumerate(lines)
        )
        geometry = PageGeometry(
            source_width=500.0,
            source_height=500.0,
            source_frame="pdf_top_left_points",
            crop_box=None,
            rotation=0,
            bitmap_width=500,
            bitmap_height=500,
            render_dpi=72,
            source_to_canonical=dict(a=0.002, b=0.0, c=0.0, d=0.002, e=0.0, f=0.0),
            preprocessing_transforms=(),
            orientation_normalized=False,
        )
        page = PageObservation(
            observation_id=oid,
            attempt_id=attempt.attempt_id,
            page_number=1,
            state="observed",
            method="native",
            routing_signals=RoutingSignals(
                nonspace_characters=100,
                word_count=20,
                printable_ratio=1.0,
                invalid_boxes=0,
                reason="synthetic",
            ),
            geometry=geometry,
            text="\n".join(lines),
            regions=regions,
            tokens=(),
            source_artifact_ids=(artifact.artifact_id,),
            error=None,
        )
        journal.save_page(
            page.model_copy(
                update={
                    "state": "pending",
                    "method": None,
                    "geometry": None,
                    "text": None,
                    "regions": (),
                    "source_artifact_ids": (),
                }
            )
        )
        journal.save_page(page.model_copy(update={"state": "observing"}))
        journal.save_page(page)
        offset = 1 if variant.get("conflict") else 0
        sections = [("header", (tuple(r.region_id for r in regions[:4]),))]
        if offset:
            sections.append(("header", ((regions[4].region_id,),)))
        sections += [
            ("table", tuple((r.region_id,) for r in regions[4 + offset : 6 + offset])),
            ("totals", (tuple(r.region_id for r in regions[6 + offset :]),)),
        ]
        declarations = tuple(
            UnitDeclaration(
                primary_page=1,
                kind=kind,
                expected_roles=ROLES[kind],
                groups=groups,
                context_token_ids=(),
            )
            for kind, groups in sections
        )

        yield dict(
            stage=stage,
            journal=journal,
            files=files,
            profile=profile,
            source=source,
            document=document,
            attempt=attempt,
            observations=(page,),
            declarations=declarations,
            provider=provider,
            tmp=tmp_path,
        )
    engine.dispose()


def run(context, **kwargs):
    c = context
    return c["stage"].run(
        c["source"],
        c["document"],
        c["attempt"],
        c["observations"],
        c["declarations"],
        c["profile"],
        deadline=time.monotonic() + 300,
        **kwargs,
    )


def test_complete_model_merge_preserves_duplicate_rows_and_publication(context):
    result = run(context)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert [r.description.value for r in result.candidate.line_items] == ["Bolt", "Bolt"]
    assert result.candidate.line_items[0].row_id != result.candidate.line_items[1].row_id
    assert result.candidate.printed_tax.value == "0.00"
    assert all(ref.call_id for ref in result.candidate.mapping_evidence())
    assert context["journal"].get_candidate(context["attempt"].attempt_id)


@pytest.mark.parametrize("fault", ["syntax", "schema"])
def test_exactly_one_shape_repair_keeps_unit_and_prior(context, fault):
    c = context
    c["provider"].fault = fault
    c["provider"].at = 1
    result = run(c)
    assert result.attempt.state == "succeeded", result.attempt.reason
    first, second = c["provider"].calls[:2]
    assert first[0] == second[0]
    assert second[1]["repair_kind"] == fault and second[1]["repair_output"]
    assert len(c["provider"].calls) == 4


@pytest.mark.parametrize("fault", ["foreign", "timeout", "truncated", "usage", "missing_group"])
def test_non_shape_failure_has_no_repair_or_candidate(context, fault):
    c = context
    c["provider"].fault = fault
    c["provider"].at = 2 if fault == "missing_group" else 1
    result = run(c)
    assert result.attempt.state == "failed" and result.candidate is None
    assert len(c["provider"].calls) == c["provider"].at
    assert c["journal"].get_candidate(c["attempt"].attempt_id) is None


def saved_calls(context):
    from extraction_workbench.contracts import ModelCall

    with context["journal"].engine.connect() as connection:
        return tuple(
            ModelCall.model_validate_json(raw)
            for raw in connection.execute(
                text("SELECT record FROM model_calls WHERE attempt_id=:id ORDER BY rowid"),
                {"id": str(context["attempt"].attempt_id)},
            ).scalars()
        )


def test_second_shape_failure_stops_at_two_calls_and_retains_artifacts(context):
    context["provider"].fault = "persistent_syntax"
    result = run(context)
    assert result.attempt.state == "failed" and result.candidate is None
    calls = saved_calls(context)
    assert len(calls) == len(context["provider"].calls) == 2
    assert [c.call_number for c in calls] == [1, 2]
    assert all(c.error.code == "invalid_model_output" for c in calls)
    for call in calls:
        for identity in [call.request_artifact_id, call.response_artifact_id]:
            assert context["files"].read_bytes(
                identity, lookup=context["journal"].get_artifact, max_bytes=1_000_000
            )


@pytest.mark.parametrize("fault,at", [("duplicate_group", 2), ("missing_role", 1)])
def test_structurally_valid_coverage_failures_are_not_repaired(context, fault, at):
    context["provider"].fault = fault
    context["provider"].at = at
    result = run(context)
    assert result.attempt.reason.code == "incomplete_source_coverage"
    assert len(context["provider"].calls) == at


def test_valid_wrong_source_choice_is_retained_as_measurable_error(context):
    context["provider"].fault = "wrong_valid"
    context["provider"].at = 1
    result = run(context)
    assert result.attempt.state == "succeeded"
    assert result.candidate.vendor_name.value == "Vendor"
    assert result.candidate.vendor_name.value != "ACME"  # Independent semantic expectation.
    assert len(context["provider"].calls) == 3
    assert all(c.call_number == 1 for c in saved_calls(context))


@pytest.mark.parametrize(
    "fault,expected", [("ambiguous", "ambiguous"), ("unreadable", "unreadable")]
)
def test_explicit_uncertainty_is_not_promoted_to_extracted(context, fault, expected):
    context["provider"].fault = fault
    context["provider"].at = 1
    result = run(context)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert result.candidate.vendor_name.status == expected
    assert result.candidate.vendor_name.value is None
    assert result.candidate.vendor_name.evidence


@pytest.mark.parametrize("context", [{"conflict": True}], indirect=True)
def test_conflicting_source_quotes_remain_ambiguous(context):
    result = run(context)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert result.candidate.vendor_name.status == "ambiguous"
    assert result.candidate.vendor_name.raw_text == "ACME\nOTHER"
    assert len(result.candidate.vendor_name.evidence) == 2


@pytest.mark.parametrize("context", [{"fragments": True}], indirect=True)
def test_text_fragments_join_with_explicit_host_rule(context):
    context["provider"].fault = "fragments"
    context["provider"].at = 1
    result = run(context)
    assert result.attempt.state == "succeeded", result.attempt.reason
    assert result.candidate.vendor_name.value == "ACME Tools"
    assert result.candidate.vendor_name.raw_text == "ACME\nTools"
    assert result.candidate.vendor_name.normalization_rule.startswith(
        "extract-model-merge-v1/text-fragments/"
    )


@pytest.mark.parametrize("context", [{"tax_missing": True}], indirect=True)
def test_missing_tax_stays_distinct_from_printed_zero(context):
    result = run(context)
    assert result.attempt.state == "succeeded"
    assert result.candidate.printed_tax.status == "missing"
    assert result.candidate.printed_tax.value is None
    assert not result.candidate.printed_tax.evidence


def test_expired_document_deadline_prevents_all_inference(context):
    c = context
    result = c["stage"].run(
        c["source"],
        c["document"],
        c["attempt"],
        c["observations"],
        c["declarations"],
        c["profile"],
        deadline=time.monotonic() - 1,
    )
    assert result.attempt.reason.code == "stage_timeout"
    assert not c["provider"].calls


def test_cancelled_stage_retains_interrupted_attempt_without_inference(context):
    cancelled = Event()
    cancelled.set()
    result = run(context, cancelled=cancelled)
    assert result.attempt.state == "interrupted"
    assert not context["provider"].calls


def test_full_frozen_unit_coverage_is_required_before_calls(context):
    context["declarations"] = context["declarations"][:-1]
    result = run(context)
    assert result.attempt.state == "failed"
    assert not context["provider"].calls
    assert result.candidate is None


def test_terminal_attempt_cannot_reset_call_budget(context):
    from extraction_workbench.pipeline import PipelineError

    run(context)
    count = len(context["provider"].calls)
    with pytest.raises(PipelineError):
        run(context)
    assert len(context["provider"].calls) == count


def test_unreadable_proof_is_rejected_before_calls(context):
    from extraction_workbench.adapters.ollama import ModelError

    (context["stage"].compatibility_root / "READY.json").unlink()
    with pytest.raises(ModelError, match="compatibility_record_mismatch"):
        run(context)
    assert not context["provider"].calls


def test_mismatched_proof_revision_is_rejected_before_calls(context):
    context["stage"].compatibility_source_revision = "unlabelled-v1"
    with pytest.raises(ModelError, match="compatibility_record_mismatch"):
        run(context)
    assert not context["provider"].calls


def test_publication_failure_leaves_no_candidate_and_retains_calls(context, monkeypatch):
    from extraction_workbench.storage import JournalError

    def fail(*args, **kwargs):
        raise JournalError("invalid_journal_record")

    monkeypatch.setattr(context["journal"], "publish", fail)
    result = run(context)
    assert result.attempt.state == "failed" and result.candidate is None
    assert len(saved_calls(context)) == 3
    assert context["journal"].get_candidate(context["attempt"].attempt_id) is None
    assert any(
        a.kind == "candidate" for a in result.artifacts
    )  # Diagnostic/orphan is not publication.


@pytest.mark.parametrize("context", [{"long_unit": True}], indirect=True)
def test_indivisible_overlong_unit_fails_without_generation_or_trimming(context):
    result = run(context)
    assert result.attempt.reason.code == "context_budget_exceeded"
    assert not context["provider"].calls
    assert result.candidate is None
    assert any(a.kind == "model_response" for a in result.artifacts)


def test_attempt_deadline_is_forwarded_and_never_reset_for_repair(context):
    context["provider"].fault = "syntax"
    context["provider"].at = 1
    result = run(context)
    assert result.attempt.state == "succeeded"
    calls = context["provider"].calls
    assert all(call[1]["deadline"] <= time.monotonic() + 90 for call in calls)
    assert calls[1][0].unit.input_sha256 == calls[0][0].unit.input_sha256
    assert calls[1][2].prepared.evidence_sha256 == calls[0][2].prepared.evidence_sha256
    assert calls[1][2].prepared.schema_sha256 == calls[0][2].prepared.schema_sha256
    assert calls[1][2].request_sha256 != calls[0][2].request_sha256
    for _, _, prepared in calls[:2]:
        assert prepared.sent_prompt_tokens == Counter().count(prepared.body["prompt"])
    assert encoded("{") in calls[1][2].body["prompt"]


def test_document_budget_expiring_after_first_call_prevents_repair(context, monkeypatch):
    c = context
    provider = c["provider"]
    original = provider.run_unit
    provider.fault = "syntax"
    provider.at = 1

    def slow(profile, unit, **kwargs):
        result = original(profile, unit, **kwargs)
        # Deterministic clock fault after the prepared response; no blocking sleep/provider.
        monkeypatch.setattr(
            "extraction_workbench.pipeline.time.monotonic", lambda: kwargs["deadline"] + 1
        )
        return result

    monkeypatch.setattr(provider, "run_unit", slow)
    result = run(c)
    assert result.attempt.state == "failed"
    assert len(provider.calls) == 1
    assert result.attempt.reason.code in {"model_timeout", "stage_timeout"}


def test_partial_failure_keeps_completed_units_and_all_required_pending_units(context):
    c = context
    c["provider"].fault = "foreign"
    c["provider"].at = 2
    result = run(c)
    with c["journal"].engine.connect() as connection:
        states = list(
            connection.execute(
                text("SELECT state FROM mapping_units WHERE attempt_id=:id ORDER BY rowid"),
                {"id": str(c["attempt"].attempt_id)},
            ).scalars()
        )
    assert states == ["mapped", "failed", "pending"]
    assert result.candidate is None
    assert len(saved_calls(c)) == 2


def test_proof_changed_during_mapping_blocks_publication(context, monkeypatch):
    provider = context["provider"]
    original = provider.run_unit

    def change(profile, unit, **kwargs):
        result = original(profile, unit, **kwargs)
        if len(provider.calls) == 3:
            (context["stage"].compatibility_root / "READY.json").unlink()
        return result

    monkeypatch.setattr(provider, "run_unit", change)
    result = run(context)
    assert result.attempt.state == "failed" and result.candidate is None
    assert result.attempt.reason.code == "compatibility_record_mismatch"
    assert len(saved_calls(context)) == 3


def test_foreign_saved_observation_snapshot_rejected_before_inference(context):
    from extraction_workbench.pipeline import PipelineError

    c = context
    c["observations"] = (c["observations"][0].model_copy(update={"observation_id": uuid4()}),)
    with pytest.raises(PipelineError, match="invalid_model_mapping_request"):
        run(c)
    assert not c["provider"].calls


def test_stage_requires_exclusive_processing_ownership(context):
    from extraction_workbench.worker import OwnershipLock, WorkerError

    with OwnershipLock(context["stage"].lock_path):
        with pytest.raises(WorkerError, match="processing_busy"):
            run(context)
    assert not context["provider"].calls


def test_terminal_write_failure_is_not_reported_as_persisted_failure(context, monkeypatch):
    from extraction_workbench.pipeline import PipelineError
    from extraction_workbench.storage import JournalError

    context["provider"].fault = "foreign"
    context["provider"].at = 1

    def fail(*args, **kwargs):
        raise JournalError("journal_write_failed")

    monkeypatch.setattr(context["journal"], "update_attempt", fail)
    with pytest.raises(PipelineError, match="publication_outcome_unknown"):
        run(context)
    assert context["journal"].get_candidate(context["attempt"].attempt_id) is None
