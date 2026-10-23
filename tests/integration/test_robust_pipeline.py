"""Owned-process publication for robust policy; no real OCR in these contracts."""

import pytest
from test_audited_baseline import context as context
from test_stacked_pipeline import stacked_pdf

from extraction_workbench.ingestion import Ingester
from extraction_workbench.pipeline import RobustAuditedRoutedPipeline, RobustNativePipeline


@pytest.mark.parametrize("audited", [False, True])
def test_robust_policy_worker_and_parent_bind_same_version(context, audited):
    p, auth, journal, files, _ = context
    i = Ingester(files, journal, p.limits).ingest((stacked_pdf(),), original_filename="control.pdf")
    pipeline = (
        RobustAuditedRoutedPipeline(journal, files, audit=auth)
        if audited
        else RobustNativePipeline(journal, files)
    )
    r = pipeline.process(i.document.document_id, p)
    assert r.attempt.state == "succeeded", r.attempt.reason
    assert r.candidate.printed_total.value == "999.00"
    assert all(w.returncode == 0 and w.reaped for w in r.workers)
    code = next(i.version for i in r.attempt.version_manifest.identities if i.component == "code")
    assert "extract-stacked-rules-v2/extract-boundary-label-pair-v4" in code


@pytest.mark.parametrize("selection", ["robust-native", "robust-ocr"])
def test_batch_selector_reaches_manifest_after_valid_explicit_selection(
    monkeypatch, tmp_path, selection
):
    from pathlib import Path

    import test_development_accounting as harness

    from extraction_workbench.config import load_profile

    profile = load_profile(Path(__file__).resolve().parents[2] / "configs/extract-rules.toml")

    def stop(*args):
        raise RuntimeError("manifest_reached")

    monkeypatch.setattr(harness, "development_manifest", stop)
    with pytest.raises(RuntimeError, match="manifest_reached"):
        harness.extract_development(
            tmp_path,
            tmp_path / "out",
            profile,
            corpus_ready="a" * 64,
            pipeline=selection,
            audit=object() if selection == "robust-ocr" else None,
        )
