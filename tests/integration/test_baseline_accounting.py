"""T035 synthetic controls and explicit learner-side saved-input/report operator.

Actual expectations are read only by an explicitly invoked prepare/eval command. Never
invoke these helpers on the meaningful corpus from ordinary mentor test execution.
"""

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from pydantic import TypeAdapter

from extraction_workbench import api, evaluation
from extraction_workbench.baseline import (
    BaselineError,
    checked_file,
    digest,
    encoded,
    finish,
    new_root,
    read_file,
    write_file,
)
from extraction_workbench.config import ProcessingProfile, canonical_sha256, load_profile
from extraction_workbench.evaluation import SavedPrediction, ScoreDataset, ScoreDocument
from extraction_workbench.pipeline import PipelineRun

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "configs/extract-rules.toml"
MODEL = ROOT / "configs/extract-model.toml"
CASE_IDS = tuple(f"dev-{i:03}" for i in range(1, 13))


def pack(root, expected_ready):
    raw = read_file(root, "READY.json")
    if digest(raw) != expected_ready:
        raise BaselineError("ready_identity_mismatch")
    receipt = json.loads(raw)
    files = receipt["files"]
    if not isinstance(files, dict) or not 1 <= len(files) <= 128:
        raise BaselineError("invalid_pack")
    for name, sha in files.items():
        if (
            not isinstance(name, str)
            or "\\" in name
            or str(Path(name)) != name
            or not isinstance(sha, str)
            or not re.fullmatch("[a-f0-9]{64}", sha)
        ):
            raise BaselineError("invalid_member")
        checked_file(root, name, sha)
    return receipt


def member(root, receipt, name):
    if name not in receipt["files"]:
        raise BaselineError("missing_member")
    return checked_file(root, name, receipt["files"][name])


def prepare_initial(
    rules_input, rules_run, model_run, output, *, rules_ready, source_ready, model_ready
):
    """Explicit learner-side development label consumer; never called by extraction."""
    try:
        baseline = pack(rules_input, rules_ready)
        source = pack(rules_run, source_ready)
        model = pack(model_run, model_ready)
        if (
            baseline["version"] != "extract-audited-prepared-v1"
            or source["version"] != "extract-audited-rules-batch-v1"
            or model["version"] != "extract-fixed-model-batch-v1"
            or baseline["case_count"] != 12
            or baseline["smoke_case_count"] != 10
            or source["intended_case_count"] != 12
            or model["intended_case_count"] != 12
            or source["execution_complete"] is not True
            or model["source_ready_sha256"] != source_ready
            or json.loads(member(rules_input, baseline, "projection.json"))[
                "source_run_ready_sha256"
            ]
            != source_ready
        ):
            raise BaselineError("incompatible_initial_inputs")
        dataset_bytes = member(rules_input, baseline, "dataset.json")
        data = ScoreDataset.model_validate_json(dataset_bytes)
        if (
            tuple(c.case_id for c in data.cases) != CASE_IDS
            or sum(c.smoke for c in data.cases) != 10
            or data.dataset_sha256 != baseline["dataset_sha256"]
            or data.dataset_sha256
            != digest(encoded([c.model_dump(mode="json") for c in data.cases]))
        ):
            raise BaselineError("initial_denominator_mismatch")
        labels = {}
        for c in data.cases:
            name = f"labels/{c.label_sha256}.json"
            raw = member(rules_input, baseline, name)
            if (
                digest(raw) != c.label_sha256
                or ScoreDocument.model_validate_json(raw) != c.expected
            ):
                raise BaselineError("label_identity_mismatch")
            labels[name] = raw
        manifest = api.SavedEvaluationManifest.model_validate_json(
            member(rules_input, baseline, "manifest.json")
        )
        old_bytes = member(rules_input, baseline, "predictions.json")
        if (
            digest(dataset_bytes) != manifest.dataset_file_sha256
            or digest(old_bytes) != manifest.predictions_file_sha256
            or old_bytes != member(rules_run, source, "predictions.json")
            or manifest.configuration_sha256 != source["configuration_sha256"]
            or manifest.code_identity != source["code_identity"]
            or manifest.mode != "rules"
            or manifest.expected_errors
        ):
            raise BaselineError("baseline_provenance_mismatch")
        old_predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(old_bytes)
        old = {p.case_id: p for p in old_predictions}
        public = json.loads(member(rules_run, source, "source-inputs.json"))
        if (
            len(old) != 12
            or len(old_predictions) != 12
            or len(public) != 12
            or {c.case_id: c.source_sha256 for c in data.cases}
            != {p["case_id"]: p["sha256"] for p in public}
        ):
            raise BaselineError("source_membership_mismatch")
        profile = ProcessingProfile.model_validate_json(
            member(model_run, model, "configuration.json")
        )
        plan = json.loads(member(model_run, model, "plan.json"))
        if (
            profile.mode != "model"
            or plan["source_ready_sha256"] != source_ready
            or digest(encoded(plan)) != model["source_plan_sha256"]
            or plan["boundary_policy"] != model["boundary_policy"]
        ):
            raise BaselineError("model_plan_mismatch")
        prediction_bytes = member(model_run, model, "predictions.json")
        predictions = TypeAdapter(tuple[SavedPrediction, ...]).validate_json(prediction_bytes)
        saved = {p.case_id: p for p in predictions}
        missing = [c.case_id for c in data.cases if c.case_id not in saved]
        if (
            len(saved) != len(predictions)
            or not set(saved).issubset(CASE_IDS)
            or model["prediction_count"] != len(predictions)
            or model["unpredicted_case_ids"] != missing
            or (model["execution_complete"] is True and missing)
        ):
            raise BaselineError("prediction_denominator_mismatch")
        outcome_records = json.loads(member(model_run, model, "outcomes.json"))
        outcomes = {x["case_id"]: x for x in outcome_records}
        if len(outcomes) != len(outcome_records) or set(outcomes) != set(CASE_IDS):
            raise BaselineError("outcome_denominator_mismatch")
        if model["execution_kind"] not in {"real_adapter", "simulated"}:
            raise BaselineError("invalid_execution_kind")
        mode = "model" if model["execution_kind"] == "real_adapter" else "simulated"
        for outcome in outcomes.values():
            calls = outcome.get("retained_model_call_count")
            execution = outcome.get("model_execution")
            if calls is not None and (type(calls) is not int or calls < 0):
                raise BaselineError("invalid_call_count")
            if execution == "not_invoked" and calls != 0:
                raise BaselineError("invalid_noninvoked_calls")
        joins = []
        for c in data.cases:
            prior = old.get(c.case_id)
            if prior is None or (
                prior.source_sha256,
                prior.configuration_sha256,
                prior.code_identity,
                prior.mode,
            ) != (c.source_sha256, manifest.configuration_sha256, manifest.code_identity, "rules"):
                raise BaselineError("baseline_case_mismatch")
            original = PipelineRun.model_validate_json(
                member(rules_run, source, f"cases/{c.case_id}/pipeline.json")
            )
            if (
                original.attempt.attempt_id != prior.attempt_id
                or original.attempt.document_id != prior.document_id
                or original.attempt.state != prior.state
                or original.candidate != prior.candidate
            ):
                raise BaselineError("baseline_attempt_mismatch")
            p = saved.get(c.case_id)
            if p is None:
                joins.append(
                    dict(
                        case_id=c.case_id,
                        observation_join="unverified_missing_prediction",
                        model_outcome=outcomes[c.case_id],
                    )
                )
                continue
            if (
                p.source_sha256 != c.source_sha256
                or p.configuration_sha256 != profile.configuration_sha256
                or p.code_identity != model["code_identity"]
                or p.mode != mode
                or p.execution_kind != model["execution_kind"]
            ):
                raise BaselineError("model_prediction_mismatch")
            outcome = outcomes[c.case_id]
            if outcome["state"] != p.state or outcome.get("error_code") != (
                p.error.code if p.error else None
            ):
                raise BaselineError("outcome_prediction_mismatch")
            result = PipelineRun.model_validate_json(
                member(model_run, model, f"cases/{c.case_id}/pipeline.json")
            )
            join = json.loads(member(model_run, model, f"cases/{c.case_id}/identity-join.json"))
            if (
                str(prior.document_id) != join["source_document_id"]
                or str(prior.attempt_id) != join["source_attempt_id"]
                or str(p.document_id) != join["document_id"]
                or str(p.attempt_id) != join["attempt_id"]
                or result.attempt.document_id != p.document_id
                or result.attempt.attempt_id != p.attempt_id
                or result.attempt.configuration_sha256 != p.configuration_sha256
                or result.attempt.state != p.state
                or result.candidate != p.candidate
                or result.attempt.reason != p.error
                or result.attempt.version_manifest != p.version_manifest
                or [canonical_sha256(x) for x in original.observations]
                != join["original_observation_sha256"]
                or [canonical_sha256(x) for x in result.observations]
                != join["rebound_observation_sha256"]
                or not original.observations
                or len(original.observations) != len(result.observations)
            ):
                raise BaselineError("model_attempt_mismatch")
            artifact_map = {a["original_id"]: a["new_id"] for a in join["artifacts"]}
            if len(artifact_map) != len(join["artifacts"]) or len(
                set(artifact_map.values())
            ) != len(artifact_map):
                raise BaselineError("artifact_rebind_mismatch")
            for item in join["artifacts"]:
                sha = item["sha256"]
                if not isinstance(sha, str) or not re.fullmatch("[a-f0-9]{64}", sha):
                    raise BaselineError("invalid_artifact_hash")
                for root, key in [(rules_run, "original_id"), (model_run, "new_id")]:
                    locator = f"artifacts/objects/{UUID(item[key]).hex}/data"
                    checked_file(root, locator, sha)
            for a, b in zip(original.observations, result.observations, strict=True):
                expected = a.model_dump(mode="json")
                expected.update(
                    attempt_id=str(p.attempt_id),
                    source_artifact_ids=[artifact_map[str(k)] for k in a.source_artifact_ids],
                )
                if expected != b.model_dump(mode="json"):
                    raise BaselineError("observation_changed")
            joins.append(
                dict(
                    case_id=c.case_id,
                    observation_join="preserved_except_recorded_rebinding",
                    page_count=len(original.observations),
                    model_outcome=outcome,
                    **join,
                )
            )
        new_manifest = api.SavedEvaluationManifest(
            version="extract-saved-eval-v1",
            dataset_file_sha256=digest(dataset_bytes),
            predictions_file_sha256=digest(prediction_bytes),
            configuration_sha256=profile.configuration_sha256,
            code_identity=model["code_identity"],
            mode=mode,
            expected_errors={},
        )
        output = new_root(output, (rules_input, rules_run, model_run))
        hashes = {}
        write_file(output, "dataset.json", dataset_bytes, hashes)
        write_file(output, "predictions.json", prediction_bytes, hashes)
        write_file(output, "manifest.json", new_manifest.model_dump_json().encode(), hashes)
        for name, raw in labels.items():
            write_file(output, name, raw, hashes)
        write_file(
            output,
            "provenance.json",
            encoded(
                dict(
                    version="extract-initial-comparison-input-v1",
                    rules_input_ready_sha256=rules_ready,
                    rules_source_ready_sha256=source_ready,
                    model_source_ready_sha256=model_ready,
                    source_plan_sha256=model["source_plan_sha256"],
                    prepared_ready_sha256=model["prepared_ready_sha256"],
                    boundary_policy=model["boundary_policy"],
                    cases=joins,
                    rules_configuration_sha256=manifest.configuration_sha256,
                    model_configuration_sha256=profile.configuration_sha256,
                    rules_code_identity=manifest.code_identity,
                    model_code_identity=model["code_identity"],
                    access_limit="procedural initial-development only; not OS isolation",
                    support_sha256=digest(Path(__file__).read_bytes()),
                    lock_sha256=digest((ROOT / "uv.lock").read_bytes()),
                )
            ),
            hashes,
        )
        return finish(
            output,
            dict(
                version="extract-initial-model-prepared-v1",
                case_count=12,
                smoke_case_count=10,
                dataset_sha256=data.dataset_sha256,
                prediction_count=len(predictions),
                unpredicted_case_ids=missing,
                observation_case_count=len(predictions),
                execution_kind=model["execution_kind"],
                configuration_sha256=profile.configuration_sha256,
                code_identity=model["code_identity"],
                quality_gate="not_assessed",
            ),
            hashes,
        )
    except BaselineError:
        raise
    except (OSError, ValueError, TypeError, KeyError):
        raise BaselineError("invalid_initial_preparation") from None


def retained_command(argv, output, *, report=False):
    proc = subprocess.run(
        [sys.executable, "-m", "extraction_workbench.cli", *argv],
        cwd=ROOT,
        capture_output=True,
        timeout=60,
        check=False,
    )
    hashes = {}
    write_file(output, "stdout.json", proc.stdout, hashes)
    write_file(output, "stderr.txt", proc.stderr, hashes)
    command = dict(argv=argv, actual_exit=proc.returncode, elapsed_limit_seconds=60)
    write_file(output, "command.json", encoded(command), hashes)
    if report and (output / "report/READY.json").exists():
        for path in sorted((output / "report").rglob("*")):
            if path.is_file():
                hashes[str(path.relative_to(output))] = digest(path.read_bytes())
    finish(
        output,
        dict(
            version="extract-initial-command-v1",
            actual_exit=proc.returncode,
            command=command,
            report_published=report and "report/READY.json" in hashes,
            quality_gate="not_assessed",
            support_sha256=digest(Path(__file__).read_bytes()),
            reporting_sha256=digest((ROOT / "src/extraction_workbench/evaluation.py").read_bytes()),
            cli_sha256=digest((ROOT / "src/extraction_workbench/cli.py").read_bytes()),
            lock_sha256=digest((ROOT / "uv.lock").read_bytes()),
        ),
        hashes,
    )
    return proc.returncode


def run_report(inputs, profile, split, output):
    output = new_root(output, (inputs,))
    return retained_command(
        [
            "eval",
            "--input",
            str(inputs),
            "--config",
            str(profile),
            "--split",
            split,
            "--output",
            str(output / "report"),
        ],
        output,
        report=True,
    )


def run_comparison(baseline, candidate, output):
    a, b = (
        json.loads(read_file(baseline, "READY.json")),
        json.loads(read_file(candidate, "READY.json")),
    )
    ids = [str(UUID(x["run_id"])) for x in [a, b]]
    output = new_root(output, (baseline, candidate))
    return retained_command(
        [
            "compare",
            "--baseline",
            ids[0],
            "--candidate",
            ids[1],
            "--baseline-dir",
            str(baseline),
            "--candidate-dir",
            str(candidate),
        ],
        output,
    )


def controls(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def saved(tmp_path):
    """Independent fabricated expectations/predictions/observations; no providers or runtime."""
    c = controls("t035_scoring_controls", "tests/unit/test_scoring.py")
    e = controls("t035_evidence_controls", "tests/unit/test_evidence.py")
    rules, model = load_profile(RULES), load_profile(MODEL)
    roots = {key: tmp_path / key for key in ["rules_input", "rules_run", "model_run"]}
    hashes = {key: {} for key in roots}

    def put(key, name, value, raw=False):
        payload = value if raw else encoded(value)
        if name in hashes[key]:
            assert (roots[key] / name).read_bytes() == payload
            return
        write_file(roots[key], name, payload, hashes[key])

    cases, baseline_predictions, model_predictions, public = [], [], [], []
    for i, identity in enumerate(CASE_IDS, 1):
        source, document, attempt, page, _ = e.records.__wrapped__()
        source_bytes = f"independent synthetic source {i}".encode()
        sha = digest(source_bytes)
        label = c.document()
        label_bytes = label.model_dump_json().encode()
        case = c.case(
            i,
            case_id=identity,
            source_sha256=sha,
            expected=label,
            label_sha256=digest(label_bytes),
            smoke=i <= 10,
            source_kind="scanned" if i % 4 == 0 else "native",
        )
        cases.append(case)
        old_error = c.prediction(state="failed").error.model_copy(
            update={"document_id": document.document_id, "attempt_id": attempt.attempt_id}
        )
        old = attempt.model_copy(
            update={
                "configuration_sha256": rules.configuration_sha256,
                "state": "failed",
                "reason": old_error,
                "finished_at": attempt.started_at,
            }
        )
        base_pred = c.prediction(
            case,
            state="failed",
            mode="rules",
            code_identity="old-code",
            configuration_sha256=rules.configuration_sha256,
            document_id=old.document_id,
            attempt_id=old.attempt_id,
            error=old_error,
        )
        baseline_predictions.append(base_pred.model_dump(mode="json"))
        put(
            "rules_run",
            f"cases/{identity}/pipeline.json",
            PipelineRun(
                attempt=old, candidate=None, observations=(page,), workers=(), artifacts=()
            ).model_dump(mode="json"),
        )
        if i == 1:
            pred = c.prediction(
                case,
                doc=c.document(vendor_name=c.field("Wrong vendor")),
                mode="simulated",
                code_identity="saved-model-code",
                configuration_sha256=model.configuration_sha256,
            )
        else:
            doc_id, att_id = uuid4(), uuid4()
            error = old_error.model_copy(update={"document_id": doc_id, "attempt_id": att_id})
            pred = c.prediction(
                case,
                state="failed",
                mode="simulated",
                code_identity="saved-model-code",
                configuration_sha256=model.configuration_sha256,
                document_id=doc_id,
                attempt_id=att_id,
                error=error,
            )
        model_predictions.append(pred.model_dump(mode="json"))
        new = old.model_copy(
            update={
                "document_id": pred.document_id,
                "attempt_id": pred.attempt_id,
                "configuration_sha256": model.configuration_sha256,
                "state": pred.state,
                "reason": pred.error,
                "version_manifest": pred.version_manifest,
            }
        )
        new_artifact = uuid4()
        rebound = page.model_copy(
            update={"attempt_id": pred.attempt_id, "source_artifact_ids": (new_artifact,)}
        )
        put(
            "model_run",
            f"cases/{identity}/pipeline.json",
            PipelineRun(
                attempt=new,
                candidate=pred.candidate,
                observations=(rebound,),
                workers=(),
                artifacts=(),
            ).model_dump(mode="json"),
        )
        put(
            "model_run",
            f"cases/{identity}/identity-join.json",
            dict(
                source_document_id=str(old.document_id),
                source_attempt_id=str(old.attempt_id),
                document_id=str(pred.document_id),
                attempt_id=str(pred.attempt_id),
                original_observation_sha256=[canonical_sha256(page)],
                rebound_observation_sha256=[canonical_sha256(rebound)],
                artifacts=[
                    dict(original_id=str(source.artifact_id), new_id=str(new_artifact), sha256=sha)
                ],
            ),
        )
        put("rules_run", f"artifacts/objects/{source.artifact_id.hex}/data", source_bytes, raw=True)
        put("model_run", f"artifacts/objects/{new_artifact.hex}/data", source_bytes, raw=True)
        public.append(dict(case_id=identity, sha256=sha))
        put("rules_input", f"labels/{case.label_sha256}.json", label_bytes, raw=True)
    data = ScoreDataset(
        dataset_sha256=digest(encoded([c.model_dump(mode="json") for c in cases])),
        cases=tuple(cases),
    )
    put("rules_input", "dataset.json", data.model_dump_json().encode(), raw=True)
    put("rules_input", "predictions.json", baseline_predictions)
    put("rules_run", "predictions.json", baseline_predictions)
    put("rules_run", "source-inputs.json", public)
    source_receipt = finish(
        roots["rules_run"],
        dict(
            version="extract-audited-rules-batch-v1",
            intended_case_count=12,
            prediction_count=12,
            execution_complete=True,
            unpredicted_case_ids=[],
            configuration_sha256=rules.configuration_sha256,
            code_identity="old-code",
        ),
        hashes["rules_run"],
    )
    source_ready = digest(read_file(roots["rules_run"], "READY.json"))
    put("rules_input", "projection.json", dict(source_run_ready_sha256=source_ready))
    manifest = api.SavedEvaluationManifest(
        version="extract-saved-eval-v1",
        dataset_file_sha256=hashes["rules_input"]["dataset.json"],
        predictions_file_sha256=hashes["rules_input"]["predictions.json"],
        configuration_sha256=rules.configuration_sha256,
        code_identity="old-code",
        mode="rules",
        expected_errors={},
    )
    put("rules_input", "manifest.json", manifest.model_dump(mode="json"))
    finish(
        roots["rules_input"],
        dict(
            version="extract-audited-prepared-v1",
            case_count=12,
            smoke_case_count=10,
            dataset_sha256=data.dataset_sha256,
        ),
        hashes["rules_input"],
    )
    put("model_run", "configuration.json", model.model_dump(mode="json"))
    put("model_run", "predictions.json", model_predictions)
    put(
        "model_run",
        "outcomes.json",
        [
            dict(
                case_id=p["case_id"],
                state=p["state"],
                error_code=p["error"]["code"] if p["error"] else None,
                model_eligible=i == 0,
                model_execution="attempted" if i == 0 else "not_invoked",
                retained_model_call_count=3 if i == 0 else 0,
            )
            for i, p in enumerate(model_predictions)
        ],
    )
    plan = dict(source_ready_sha256=source_ready, boundary_policy="synthetic-later-policy")
    put("model_run", "plan.json", plan)
    finish(
        roots["model_run"],
        dict(
            version="extract-fixed-model-batch-v1",
            source_ready_sha256=source_ready,
            source_plan_sha256=digest(encoded(plan)),
            prepared_ready_sha256="e" * 64,
            intended_case_count=12,
            prediction_count=12,
            execution_complete=True,
            unpredicted_case_ids=[],
            execution_kind="simulated",
            code_identity="saved-model-code",
            boundary_policy=plan["boundary_policy"],
        ),
        hashes["model_run"],
    )
    assert source_receipt["prediction_count"] == 12
    return dict(
        **roots,
        output=tmp_path / "prepared",
        rules_ready=digest(read_file(roots["rules_input"], "READY.json")),
        source_ready=source_ready,
        model_ready=digest(read_file(roots["model_run"], "READY.json")),
    )


def inventory(root):
    return {
        str(p.relative_to(root)): digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()
    }


def mutate(root, member, change):
    p = root / member
    obj = json.loads(p.read_bytes())
    change(obj)
    p.chmod(0o600)
    p.write_bytes(encoded(obj))
    ready = json.loads((root / "READY.json").read_bytes())
    ready["files"][member] = digest(p.read_bytes())
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(encoded(ready))


def test_preparation_is_byte_preserving_no_scoring_and_keeps_all_cases(saved, monkeypatch):
    before = {key: inventory(saved[key]) for key in ["rules_input", "rules_run", "model_run"]}
    monkeypatch.setattr(evaluation, "score", lambda *a, **k: pytest.fail("preparation scored"))
    monkeypatch.setattr(api, "Workbench", lambda *a, **k: pytest.fail("preparation extracted"))
    ready = prepare_initial(**saved)
    assert ready["case_count"] == 12 and ready["smoke_case_count"] == 10
    assert ready["observation_case_count"] == 12 and ready["unpredicted_case_ids"] == []
    assert ready["execution_kind"] == "simulated" and ready["quality_gate"] == "not_assessed"
    for name, sha in ready["files"].items():
        assert digest((saved["output"] / name).read_bytes()) == sha
    for name in ["dataset.json", *[n for n in before["rules_input"] if n.startswith("labels/")]]:
        assert (saved["output"] / name).read_bytes() == (saved["rules_input"] / name).read_bytes()
    assert (saved["output"] / "predictions.json").read_bytes() == (
        saved["model_run"] / "predictions.json"
    ).read_bytes()
    assert all(inventory(saved[key]) == inv for key, inv in before.items())
    with pytest.raises((BaselineError, FileExistsError)):
        prepare_initial(**saved)


@pytest.mark.parametrize("key", ["rules_ready", "source_ready", "model_ready"])
def test_explicit_ready_hash_mismatch_stops_before_publication(saved, key):
    saved[key] = "0" * 64
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


@pytest.mark.parametrize("member", ["dataset.json", "manifest.json", "predictions.json"])
def test_tampered_input_member_fails_without_output(saved, member):
    p = saved["rules_input"] / member
    p.chmod(0o600)
    p.write_text("{}")
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


@pytest.mark.parametrize(
    "change", ["case", "source", "code", "mode", "config", "duplicate", "usage"]
)
def test_rehashed_false_prediction_joins_fail(saved, change):
    def update(preds):
        if change == "duplicate":
            preds.append(preds[0])
        elif change == "usage":
            preds[0]["usage"]["input_tokens"] = -1
        else:
            preds[0][
                {
                    "case": "case_id",
                    "source": "source_sha256",
                    "code": "code_identity",
                    "mode": "mode",
                    "config": "configuration_sha256",
                }[change]
            ] = {
                "case": "unexpected",
                "source": "f" * 64,
                "code": "wrong",
                "mode": "rules",
                "config": "f" * 64,
            }[change]

    mutate(saved["model_run"], "predictions.json", update)
    saved["model_ready"] = digest(read_file(saved["model_run"], "READY.json"))
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


@pytest.mark.parametrize("change", ["text", "geometry", "region", "artifact", "attempt"])
def test_frozen_observation_mutation_is_not_hidden_by_rehash(saved, change):
    def update(value):
        page = value["observations"][0]
        if change == "text":
            page["text"] += " changed"
        elif change == "geometry":
            page["geometry"]["bitmap_width"] += 1
        elif change == "region":
            page["regions"][0]["text"] += " changed"
        elif change == "artifact":
            page["source_artifact_ids"] = [str(uuid4())]
        else:
            value["attempt"]["attempt_id"] = str(uuid4())

    mutate(saved["model_run"], "cases/dev-001/pipeline.json", update)
    saved["model_ready"] = digest(read_file(saved["model_run"], "READY.json"))
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


def test_missing_prediction_keeps_denominator_and_unknowns(saved):
    mutate(saved["model_run"], "predictions.json", lambda xs: xs.pop())
    p = saved["model_run"] / "READY.json"
    value = json.loads(p.read_text())
    value.update(prediction_count=11, execution_complete=False, unpredicted_case_ids=["dev-012"])
    p.write_bytes(encoded(value))
    saved["model_ready"] = digest(p.read_bytes())
    ready = prepare_initial(**saved)
    assert ready["case_count"] == 12 and ready["prediction_count"] == 11
    assert ready["unpredicted_case_ids"] == ["dev-012"]


def test_failed_publication_never_has_ready(saved, monkeypatch):
    original = write_file

    def fail(root, name, payload, hashes):
        if name == "manifest.json":
            raise OSError("injected disk failure")
        original(root, name, payload, hashes)

    monkeypatch.setattr(sys.modules[__name__], "write_file", fail)
    with pytest.raises((BaselineError, OSError)):
        prepare_initial(**saved)
    assert not (saved["output"] / "READY.json").exists()


def test_saved_report_and_compare_accounting_uses_existing_cli(saved, tmp_path):
    prepare_initial(**saved)
    rules_code = run_report(saved["rules_input"], RULES, "dev", tmp_path / "rules-dev")
    model_code = run_report(saved["output"], MODEL, "dev", tmp_path / "model-dev")
    assert rules_code == model_code == 1
    assert (
        run_comparison(
            tmp_path / "rules-dev/report", tmp_path / "model-dev/report", tmp_path / "compare-dev"
        )
        == 0
    )
    comparison = json.loads((tmp_path / "compare-dev/stdout.json").read_bytes())
    assert comparison["compatible"] and comparison["quality_gate"] == "not_assessed"
    exact = next(x for x in comparison["deltas"]["counts"] if x["name"] == "exact_document")
    assert exact["baseline_denominator"] == exact["candidate_denominator"] == 12
    assert exact["baseline_correct"] == exact["candidate_correct"] == 0
    assert comparison["changes"]["configuration_sha256"]
    for mode in ["rules-dev", "model-dev", "compare-dev"]:
        root = tmp_path / mode
        ready = json.loads((root / "READY.json").read_bytes())
        assert ready["actual_exit"] == ready["command"]["actual_exit"]
        assert all(digest((root / n).read_bytes()) == sha for n, sha in ready["files"].items())
    with pytest.raises((BaselineError, FileExistsError)):
        run_report(saved["rules_input"], RULES, "dev", tmp_path / "rules-dev")


def test_smoke_and_incompatible_comparison_are_retained(saved, tmp_path):
    prepare_initial(**saved)
    assert run_report(saved["rules_input"], RULES, "dev", tmp_path / "dev") == 1
    assert run_report(saved["output"], MODEL, "smoke", tmp_path / "smoke") == 1
    assert (
        run_comparison(tmp_path / "dev/report", tmp_path / "smoke/report", tmp_path / "mismatch")
        == 2
    )
    value = json.loads((tmp_path / "mismatch/stdout.json").read_bytes())
    assert value["deltas"] is None and "split" in value["reasons"]
    raw = json.loads((tmp_path / "smoke/report/report-v1.json").read_bytes())
    assert len(raw["cases"]) == 10
    assert raw["resources"]["input_tokens"]["known_total"] is None


@pytest.mark.parametrize("kind", ["source", "model"])
def test_changed_artifact_bytes_fail_even_when_outer_member_hash_is_recomputed(saved, kind):
    root = saved["rules_run" if kind == "source" else "model_run"]
    join = json.loads((saved["model_run"] / "cases/dev-001/identity-join.json").read_bytes())
    identity = join["artifacts"][0]["original_id" if kind == "source" else "new_id"]
    member_name = f"artifacts/objects/{UUID(identity).hex}/data"
    path = root / member_name
    path.chmod(0o600)
    path.write_bytes(b"changed source bytes")
    ready = json.loads((root / "READY.json").read_bytes())
    ready["files"][member_name] = digest(path.read_bytes())
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(encoded(ready))
    if kind == "model":
        saved["model_ready"] = digest(read_file(root, "READY.json"))
    # Source mutation may also invalidate the already-bound source READY; either mismatch rejects.
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


def test_rehashed_changed_observation_and_join_still_fail_source_equality(saved):
    root = saved["model_run"]
    mutate(
        root,
        "cases/dev-001/pipeline.json",
        lambda x: x["observations"][0].update(text="Different source text"),
    )
    page = PipelineRun.model_validate_json(
        (root / "cases/dev-001/pipeline.json").read_bytes()
    ).observations[0]
    mutate(
        root,
        "cases/dev-001/identity-join.json",
        lambda x: x.update(rebound_observation_sha256=[canonical_sha256(page)]),
    )
    saved["model_ready"] = digest(read_file(root, "READY.json"))
    with pytest.raises(BaselineError, match="observation_changed"):
        prepare_initial(**saved)
    assert not saved["output"].exists()


def test_overlapping_output_never_changes_inputs(saved):
    before = inventory(saved["rules_input"])
    saved["output"] = saved["rules_input"] / "nested-output"
    with pytest.raises(BaselineError, match="overlapping_output"):
        prepare_initial(**saved)
    assert inventory(saved["rules_input"]) == before


def test_symlinked_label_rejected_before_output(saved, tmp_path):
    root = saved["rules_input"]
    label = next((root / "labels").iterdir())
    outside = tmp_path / "outside-label.json"
    label.rename(outside)
    label.symlink_to(outside)
    with pytest.raises(BaselineError, match="unsafe_path"):
        prepare_initial(**saved)
    assert not saved["output"].exists()


@pytest.mark.parametrize("kind", ["case_count", "smoke_case_count"])
def test_incomplete_initial_denominators_reject(saved, kind):
    root = saved["rules_input"]
    ready = json.loads((root / "READY.json").read_bytes())
    ready[kind] -= 1
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(encoded(ready))
    saved["rules_ready"] = digest(read_file(root, "READY.json"))
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


def test_command_failure_receipt_preserves_stderr_and_exit(saved, tmp_path):
    output = tmp_path / "invalid-command"
    assert run_report(saved["rules_input"], tmp_path / "absent.toml", "dev", output) == 2
    ready = json.loads((output / "READY.json").read_bytes())
    assert ready["actual_exit"] == 2 and ready["report_published"] is False
    assert (output / "stderr.txt").stat().st_size > 0
    assert not (output / "report/READY.json").exists()


def test_operator_cli_prepare_parses_explicit_frozen_roots(saved, capsys):
    argv = ["prepare"]
    for name, value in saved.items():
        argv.extend(["--" + name.replace("_", "-"), str(value)])
    assert main(argv) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["version"] == "extract-initial-model-prepared-v1" and value["case_count"] == 12


@pytest.mark.parametrize("change", ["state", "missing", "noninvoked_calls", "execution_kind"])
def test_transport_and_per_case_invocation_accounting_stay_distinct(saved, change):
    root = saved["model_run"]
    if change == "execution_kind":
        mutate(
            root,
            "predictions.json",
            lambda x: x[0].update(execution_kind="real_adapter", mode="model"),
        )
    else:

        def alter(xs):
            if change == "state":
                xs[0]["state"] = "failed"
            elif change == "missing":
                xs.pop()
            else:
                xs[1]["retained_model_call_count"] = 1

        mutate(root, "outcomes.json", alter)
    saved["model_ready"] = digest(read_file(root, "READY.json"))
    with pytest.raises(BaselineError):
        prepare_initial(**saved)
    assert not saved["output"].exists()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="T035 explicit saved-input and command-receipt operator"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    for name in ["rules-input", "rules-run", "model-run", "output"]:
        prep.add_argument("--" + name, type=Path, required=True)
    for name in ["rules-ready", "source-ready", "model-ready"]:
        prep.add_argument("--" + name, required=True)
    report = sub.add_parser("eval")
    for name in ["input", "config", "output"]:
        report.add_argument("--" + name, type=Path, required=True)
    report.add_argument("--split", choices=["dev", "smoke"], required=True)
    compare = sub.add_parser("compare")
    for name in ["baseline-dir", "candidate-dir", "output"]:
        compare.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            values = vars(args).copy()
            values.pop("command")
            ready = prepare_initial(**values)
            print(
                json.dumps({k: v for k, v in ready.items() if k != "files"}, sort_keys=True),
                flush=True,
            )
            return 0
        code = (
            run_report(args.input, args.config, args.split, args.output)
            if args.command == "eval"
            else run_comparison(args.baseline_dir, args.candidate_dir, args.output)
        )
        print(
            json.dumps(
                dict(output=str(args.output), actual_exit=code, quality_gate="not_assessed")
            ),
            flush=True,
        )
        return code
    except (BaselineError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        print(
            json.dumps(
                dict(error_code="initial_comparison_operation_failed", quality_gate="not_assessed")
            ),
            file=sys.stderr,
            flush=True,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
