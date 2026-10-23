"""Current audit is mandatory for stacked OCR; synthetic source-bound contracts only."""

from pathlib import Path

import pytest
from test_audit_gate import make_gate
from test_row_continuation import snapshot
from test_stacked_mapping import layout

from extraction_workbench.audit_gate import audit_identity, load_audit
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import STACKED_OCR_RULES_VERSION, RulesMapper, RulesMappingError
from extraction_workbench.pipeline import AuditedStackedRoutedPipeline, _manifest
from extraction_workbench.worker import _REQUEST, AuditedStackedRulesRequest, RulesReply, _execute

ROOT = Path(__file__).resolve().parents[2]


def saved(tmp_path):
    p, collection, review, expected = make_gate(tmp_path)
    auth = load_audit(collection, review, p, expected_review_sha256=expected)
    source, document, attempt, pages = snapshot(layout(), selected=p)
    attempt = attempt.model_copy(
        update={
            "version_manifest": _manifest(
                p,
                ROOT,
                pipeline_version=AuditedStackedRoutedPipeline.pipeline_version,
                audit=auth,
                stacked=True,
            )
        }
    )
    pages = tuple(page.model_copy(update={"method": "paddleocr"}) for page in pages)
    return p, auth, (source, document, attempt, pages)


def test_audited_stacked_ocr_preserves_exact_text_spans_and_whole_provider_boxes(tmp_path):
    p, auth, inputs = saved(tmp_path)
    result = RulesMapper(p, audit=auth, native_layout="stacked-v1").map(*inputs)
    assert result.mapped, result.failure
    assert result.rules_version == STACKED_OCR_RULES_VERSION
    assert result.proposal.printed_total.value == "999.00"
    assert result.proposal.vendor_name.value == "North Workshop Partners"
    assert len(result.proposal.line_items) == 2
    assert audit_identity(auth) in inputs[2].version_manifest.identities
    resolver = EvidenceResolver(*inputs)
    for field in result.proposal.fields():
        for ref in field.evidence:
            assert ref.method == "paddleocr"
            resolved = resolver.resolve(ref)
            assert resolved.raw_text is not None
            region = next(
                r for page in inputs[3] for r in page.regions if r.region_id == ref.region_id
            )
            assert resolved.canonical_bbox.model_dump() == pytest.approx(
                region.canonical_bbox.model_dump()
            )


def test_ungated_stacked_still_rejects_ocr(tmp_path):
    p, _, inputs = saved(tmp_path)
    result = RulesMapper(p, native_layout="stacked-v1").map(*inputs)
    assert not result.mapped and result.failure.code == "unsupported_observation_method"


@pytest.mark.parametrize("fault", ["review", "manifest", "identity", "profile"])
def test_current_audit_and_manifest_are_rechecked(tmp_path, fault):
    p, auth, inputs = saved(tmp_path)
    mapper = RulesMapper(p, audit=auth, native_layout="stacked-v1")
    if fault == "review":
        Path(auth.review).write_text("{}")
    elif fault == "manifest":
        (Path(auth.collection) / "manifest.json").write_text("{}")
    elif fault == "identity":
        attempt = inputs[2].model_copy(update={"version_manifest": _manifest(p, ROOT)})
        inputs = (inputs[0], inputs[1], attempt, inputs[3])
    else:
        inputs = (
            inputs[0],
            inputs[1],
            inputs[2].model_copy(update={"configuration_sha256": "f" * 64}),
            inputs[3],
        )
    with pytest.raises(RulesMappingError):
        mapper.map(*inputs)


def test_owned_worker_discriminator_and_current_proof_round_trip(tmp_path):
    p, auth, (source, document, attempt, observations) = saved(tmp_path)
    request = AuditedStackedRulesRequest(
        operation="audited_stacked_rules",
        source=source,
        document=document,
        attempt=attempt,
        profile=p,
        observations=observations,
        audit=auth,
    )
    restored = _REQUEST.validate_json(request.model_dump_json())
    assert type(restored) is AuditedStackedRulesRequest
    result = _execute(restored)
    assert isinstance(result, RulesReply)
    assert result.result.rules_version == STACKED_OCR_RULES_VERSION
    assert result.result.proposal.printed_tax.value == "0.00"
    Path(auth.review).unlink()
    from extraction_workbench.worker import WorkerError

    with pytest.raises(WorkerError):
        _execute(restored)
