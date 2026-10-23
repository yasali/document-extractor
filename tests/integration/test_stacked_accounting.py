"""T042 batch selection and all-case accounting; fabricated/disposable inputs only."""

import json
import threading

import pytest
import test_development_accounting as batch
from test_development_accounting import generated as generated

from extraction_workbench.baseline import BaselineError, digest
from extraction_workbench.config import load_profile
from extraction_workbench.pipeline import PipelineRun, StackedNativePipeline


def test_explicit_stacked_selection_and_all_failure_denominators(generated, tmp_path, monkeypatch):
    selected = []

    class Selected:
        pipeline_version = StackedNativePipeline.pipeline_version

        def __init__(self, *args):
            selected.append("stacked-native")

    class Rejected(batch.RejectingWorkbench):
        def __init__(self, *args):
            self.journal = self.files = None

    monkeypatch.setattr(batch, "Workbench", Rejected)
    monkeypatch.setattr(batch, "StackedNativePipeline", Selected)
    profile = load_profile(batch.ROOT / "configs/extract-rules.toml")
    output = tmp_path / "stacked"
    result, status = batch.extract_development(
        generated[0], output, profile, corpus_ready=generated[1], pipeline="stacked-native"
    )
    assert selected == ["stacked-native"] and status == 1
    assert result["pipeline"] == "stacked-native"
    assert result["prediction_count"] == 80 and result["unpredicted_case_ids"] == []
    assert result["execution_complete"] is True
    versions = json.loads((output / "versions.json").read_text())
    code = next(v for v in versions["identities"] if v["component"] == "code")["version"]
    assert code == (
        "extract-stacked-native-pipeline-v1/extract-owned-stacked-rules-worker-v1/"
        "extract-stacked-native-rules-v1/extract-boundary-label-pair-v3"
    )
    batch.load_batch(
        generated[0],
        output,
        corpus_ready=generated[1],
        run_ready=digest((output / "READY.json").read_bytes()),
    )


def test_actual_disposable_stacked_source_retains_cancelled_tail(generated, tmp_path, monkeypatch):
    stopped = threading.Event()
    real = batch.Workbench

    class StopAfterOne(real):
        def process(self, *args, **kwargs):
            try:
                return super().process(*args, **kwargs)
            finally:
                stopped.set()

    monkeypatch.setattr(batch, "Workbench", StopAfterOne)
    output = tmp_path / "actual-control"
    result, status = batch.extract_development(
        generated[0],
        output,
        load_profile(batch.ROOT / "configs/extract-rules.toml"),
        corpus_ready=generated[1],
        pipeline="stacked-native",
        cancelled=stopped,
    )
    assert status == 130 and result["prediction_count"] == 1
    assert result["execution_complete"] is False
    assert len(result["unpredicted_case_ids"]) == 79
    saved = PipelineRun.model_validate_json((output / "cases/dev-001/pipeline.json").read_bytes())
    assert saved.attempt.state == "succeeded" and saved.candidate is not None
    assert saved.workers and all(w.reaped and w.returncode == 0 for w in saved.workers)
    batch.load_batch(
        generated[0],
        output,
        corpus_ready=generated[1],
        run_ready=digest((output / "READY.json").read_bytes()),
    )


def test_stacked_cli_selector_is_explicit(generated, monkeypatch, capsys):
    seen = []

    def fake(root, output, profile, **kwargs):
        seen.append(kwargs["pipeline"])
        return {"intended_case_count": 80, "prediction_count": 0, "execution_complete": False}, 1

    monkeypatch.setattr(batch, "extract_development", fake)
    output = batch.ROOT / "var/t042-software-control-not-created"
    assert not output.exists()
    status = batch.main(
        [
            "extract",
            "--corpus",
            str(generated[0]),
            "--corpus-ready",
            generated[1],
            "--config",
            str(batch.ROOT / "configs/extract-rules.toml"),
            "--pipeline",
            "stacked-native",
            "--output",
            str(output),
        ]
    )
    assert status == 1 and seen == ["stacked-native"]
    assert json.loads(capsys.readouterr().out)["prediction_count"] == 0
    assert not output.exists()


def test_model_profile_rejects_before_any_stacked_corpus_access(tmp_path):
    profile = load_profile(batch.ROOT / "configs/extract-rules.toml").model_copy(
        update={"mode": "model"}
    )
    with pytest.raises(BaselineError, match="explicit_rules_pipeline_required"):
        batch.extract_development(
            tmp_path / "absent",
            tmp_path / "output",
            profile,
            corpus_ready="0" * 64,
            pipeline="stacked-native",
        )
    assert not (tmp_path / "output").exists()
