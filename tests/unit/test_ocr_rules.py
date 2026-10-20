"""Source-span assertions on simulated whole-line OCR observations, never OCR accuracy."""

import pytest
from test_audit_gate import make_gate
from test_rules_mapping import snapshot

from extraction_workbench.audit_gate import audit_identity, load_audit
from extraction_workbench.contracts import VersionManifest
from extraction_workbench.mapping import RulesMapper, RulesMappingError


def records(tmp_path, entries=None, *, method="paddleocr"):
    p, collection, review, sha = make_gate(tmp_path)
    auth = load_audit(collection, review, p, expected_review_sha256=sha)
    entries = entries or [
        ("Invoice INV-100", 40.0, 30.0),
        ("Currency: USD", 40.0, 60.0),
        ("Total: 246.80", 40.0, 90.0),
    ]
    source, doc, attempt, pages = snapshot(entries, selected_profile=p, whole_regions=True)
    attempt = attempt.model_copy(
        update={
            "version_manifest": VersionManifest(
                pipeline_id=attempt.version_manifest.pipeline_id,
                identities=(*attempt.version_manifest.identities, audit_identity(auth)),
            )
        }
    )
    pages = tuple(page.model_copy(update={"method": method}) for page in pages)
    return p, auth, (source, doc, attempt, pages)


def test_scalar_span_keeps_the_actual_whole_line_box(tmp_path):
    p, auth, values = records(tmp_path)
    result = RulesMapper(p, audit=auth).map(*values)
    assert result.mapped and result.rules_version == "extract-audited-ocr-rules-v1"
    total = result.proposal.printed_total
    assert total.value == "246.80" and total.raw_text == "246.80"
    (ref,) = total.evidence
    original = values[3][0].regions[-1]
    assert ref.region_id == original.region_id and ref.method == "paddleocr"
    assert (ref.raw_span.start, ref.raw_span.end) == (7, 13)
    assert original.text[ref.raw_span.start : ref.raw_span.end] == "246.80"
    from extraction_workbench.evidence import EvidenceResolver

    assert EvidenceResolver(*values).resolve(ref).canonical_bbox.model_dump() == pytest.approx(
        original.canonical_bbox.model_dump(), abs=1e-12, rel=0
    )
    assert RulesMapper(p).map(*values).failure.code == "unsupported_observation_method"


def test_one_ocr_heading_region_cannot_supply_four_column_boxes(tmp_path):
    lines = [
        ("Invoice INV-100", 40.0, 30.0),
        ("Currency: USD", 40.0, 60.0),
        ("Description Qty Unit Price Amount", 40.0, 145.0),
    ]
    p, auth, values = records(tmp_path, lines)
    result = RulesMapper(p, audit=auth).map(*values)
    assert result.proposal is None and result.failure.code == "unsupported_column_geometry"


def test_gate_identity_must_be_in_attempt_manifest(tmp_path):
    p, auth, values = records(tmp_path)
    source, doc, attempt, pages = values
    attempt = attempt.model_copy(
        update={
            "version_manifest": VersionManifest(
                pipeline_id=attempt.version_manifest.pipeline_id,
                identities=(attempt.version_manifest.identities[0],),
            )
        }
    )
    with pytest.raises(RulesMappingError, match="audit_manifest_mismatch"):
        RulesMapper(p, audit=auth).map(source, doc, attempt, pages)


def test_stale_review_cannot_be_used_by_an_existing_mapper(tmp_path):
    p, auth, values = records(tmp_path)
    mapper = RulesMapper(p, audit=auth)
    from pathlib import Path

    Path(auth.review).write_text("{}")
    with pytest.raises(RulesMappingError, match="audit_gate_rejected"):
        mapper.map(*values)


def test_configured_method_is_not_silently_substituted(tmp_path):
    p, auth, values = records(tmp_path, method="tesseract")
    result = RulesMapper(p, audit=auth).map(*values)
    assert result.proposal is None and result.failure.code == "unsupported_observation_method"


def test_malformed_trusted_snapshot_has_safe_error(tmp_path):
    p, auth, (source, doc, attempt, pages) = records(tmp_path)
    with pytest.raises(RulesMappingError, match="invalid_evidence"):
        RulesMapper(p, audit=auth).map(source, doc, None, pages)
