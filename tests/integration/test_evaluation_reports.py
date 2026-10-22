"""Synthetic reporting/comparison controls; never load an actual corpus or held-out labels."""

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from extraction_workbench import api, cli
from extraction_workbench import evaluation as ev
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import Usage

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "configs/extract-rules.toml"
spec = importlib.util.spec_from_file_location(
    "t034_scoring_controls", ROOT / "tests/unit/test_scoring.py"
)
assert spec and spec.loader
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def encoded(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def bundle(
    root,
    states=("succeeded",),
    documents=None,
    expected_errors=None,
    profile=None,
    code="synthetic-report-code",
    expected=None,
    case_changes=None,
    label_suffix=b"",
    prediction_changes=None,
):
    profile = profile or load_profile(RULES)
    (root / "labels").mkdir(parents=True)
    cases = []
    predictions = []
    for i, state in enumerate(states, 1):
        gold = expected or controls.document()
        label = gold.model_dump_json().encode() + label_suffix
        label_hash = digest(label)
        (root / "labels" / f"{label_hash}.json").write_bytes(label)
        values = dict(
            expected=gold,
            label_sha256=label_hash,
            family="synthetic-a" if i % 2 else "synthetic-b",
            source_kind=("native", "scanned", "mixed")[(i - 1) % 3],
        )
        changes = case_changes(i) if callable(case_changes) else (case_changes or {})
        case = controls.case(i, **(values | changes))
        cases.append(case)
        if state == "missing_prediction":
            continue
        pred = controls.prediction(
            case,
            doc=(documents or {}).get(i, gold),
            state=state,
            configuration_sha256=profile.configuration_sha256,
            code_identity=code,
            duration=0.0 if i == 1 else None,
            usage=Usage(input_tokens=0 if i == 1 else None, output_tokens=None),
            **(prediction_changes or {}),
        )
        predictions.append(pred.model_dump(mode="json"))
    data = ev.ScoreDataset(
        dataset_sha256=digest(encoded([c.model_dump(mode="json") for c in cases])),
        cases=tuple(cases),
    )
    (root / "dataset.json").write_bytes(data.model_dump_json().encode())
    (root / "predictions.json").write_bytes(encoded(predictions))
    (root / "manifest.json").write_bytes(
        encoded(
            dict(
                version="extract-saved-eval-v1",
                dataset_file_sha256=digest((root / "dataset.json").read_bytes()),
                predictions_file_sha256=digest((root / "predictions.json").read_bytes()),
                configuration_sha256=profile.configuration_sha256,
                code_identity=code,
                mode="rules",
                expected_errors=expected_errors or {},
            )
        )
    )
    return profile


def publish(tmp_path, **kwargs):
    root = tmp_path / "inputs"
    profile = bundle(root, **kwargs)
    receipt, code = ev.evaluate_retained(root, tmp_path / "run", "dev", profile)
    return tmp_path / "run", receipt, code


def report(root):
    return json.loads((root / "report-v1.json").read_text())


def compare(a, b):
    ar = json.loads((a / "READY.json").read_text())
    br = json.loads((b / "READY.json").read_text())
    return ev.compare_runs(a, b, UUID(ar["run_id"]), UUID(br["run_id"]))


def fingerprint(root):
    return {
        str(p.relative_to(root)): digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()
    }


def test_wrong_field_is_command_failure_while_frozen_execution_status_stays_success(tmp_path):
    wrong = controls.document(printed_total=controls.field("19.00"))
    root, ready, code = publish(tmp_path, documents={1: wrong})
    assert code == ready["evaluation_exit_code"] == 1
    assert ready["scorer_exit_code"] == ready["base_evaluation_exit_code"] == 0
    raw = json.loads((root / (ready["report_artifact_id"] + ".json")).read_text())
    assert raw["cases"][0]["result"]["state"] == "succeeded"
    assert not raw["cases"][0]["result"]["exact_document_correct"]
    assert (root / (ready["report_artifact_id"] + ".json")).read_bytes() == (
        root / "score-v1" / (ready["report_artifact_id"] + ".json")
    ).read_bytes()
    assert report(root)["quality_gate"] == "not_assessed"


def test_mixed_states_keep_all_denominators_and_unknown_resources(tmp_path):
    states = (
        "succeeded",
        "failed",
        "unavailable",
        "interrupted",
        "unsupported",
        "missing_prediction",
    )
    root, ready, code = publish(tmp_path, states=states)
    view = report(root)
    assert code == 3 and ready["case_count"] == 6 and len(view["cases"]) == 6
    exact = next(x for x in view["counts"] if x["name"] == "exact_document")
    assert exact == {"name": "exact_document", "correct": 1, "denominator": 6}
    assert view["resources"]["duration_seconds"]["known_total"] == 0.0
    assert view["resources"]["duration_seconds"]["known_case_count"] == 1
    assert len(view["resources"]["duration_seconds"]["unknown_case_ids"]) == 5
    assert view["resources"]["output_tokens"]["known_total"] is None
    assert view["semantic_evidence_support"] is None
    assert any(x["name"] == "source/scanned" for x in view["slices"])
    assert any(
        x["name"] == "execution/real_adapter" and x["case_count"] == 0 for x in view["slices"]
    )


@pytest.mark.parametrize(
    "state,expected,code",
    [
        ("failed", "controlled_failure", 0),
        ("failed", "different", 1),
        ("unavailable", "controlled_failure", 0),
        ("unavailable", "different", 3),
        ("succeeded", "controlled_failure", 1),
    ],
)
def test_only_matching_explicit_error_controls_are_waived(tmp_path, state, expected, code):
    wrong = controls.document(printed_total=controls.field("19.00"))
    root, ready, actual = publish(
        tmp_path, states=(state,), expected_errors={"synthetic-1": expected}, documents={1: wrong}
    )
    assert actual == code
    assert report(root)["cases"][0]["result"]["exact_document_correct"] is False
    assert ready["quality_gate"] == "not_assessed" and not ready["approval_available"]


@pytest.mark.parametrize(
    "rows",
    [
        [controls.row("Same", "30.00", 0), controls.row("Same", "20.00", 1)],
        [controls.row("Extra", "20.00", 0)],
        [],
        [controls.row("B", "20.00", 0), controls.row("A", "20.00", 1)],
    ],
)
def test_report_preserves_frozen_row_and_field_outcomes_exactly(tmp_path, rows):
    expected = controls.document(
        rows=[controls.row("Same", "20.00", 0), controls.row("Same", "30.00", 1)]
    )
    root, ready, _ = publish(
        tmp_path, expected=expected, documents={1: controls.document(rows=rows)}
    )
    raw = json.loads((root / (ready["report_artifact_id"] + ".json")).read_text())
    view = report(root)
    assert (
        view["cases"] == raw["cases"]
        and view["counts"] == raw["run"]["counts"]
        and view["slices"] == raw["slices"]
    )


def test_same_run_comparison_is_read_only_and_never_reads_labels_or_rescores(tmp_path, monkeypatch):
    root, _, _ = publish(tmp_path)
    before = fingerprint(root)
    original = Path.open

    def guard(path, *args, **kwargs):
        if "labels" in path.parts or path.name == "dataset.json":
            pytest.fail("compare looked up labels")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    monkeypatch.setattr(ev, "score", lambda *a, **k: pytest.fail("compare rescored"))
    monkeypatch.setattr(api, "Workbench", lambda *a, **k: pytest.fail("compare entered extraction"))
    result, code = compare(root, root)
    assert code == 0 and result["compatible"] and result["reasons"] == []
    assert all(
        x["delta_correct"] == x["delta_denominator"] == 0 for x in result["deltas"]["counts"]
    )
    assert result["deltas"]["resources"]["output_tokens"]["delta_known_total"] is None
    assert result["changes"] == {} and all(
        not c["field_changes"] for c in result["deltas"]["cases"]
    )
    monkeypatch.undo()
    assert fingerprint(root) == before


def test_configuration_and_code_changes_are_reported_not_rejected(tmp_path):
    a, _, _ = publish(tmp_path / "a")
    from extraction_workbench.config import ProcessingProfile

    values = load_profile(RULES).model_dump(mode="json")
    values["conventions"]["number_convention"] = "decimal_point"
    changed = ProcessingProfile.model_validate_json(json.dumps(values))
    b, _, _ = publish(tmp_path / "b", profile=changed, code="synthetic-changed-code")
    result, code = compare(a, b)
    assert code == 0 and result["compatible"]
    assert set(result["changes"]) >= {"configuration_sha256", "code_identity"}


def test_legacy_pack_remains_comparable(tmp_path):
    profile = bundle(tmp_path / "inputs")
    legacy = tmp_path / "legacy"
    api.evaluate_saved(tmp_path / "inputs", legacy, "dev", profile)
    new, _, _ = publish(tmp_path / "new")
    result, code = compare(legacy, new)
    assert code == 0 and result["compatible"]
    assert result["validation_scope"] == "report_and_provenance_members_without_label_lookup"


def test_worse_candidate_comparison_completes_without_quality_pass(tmp_path):
    a, _, _ = publish(tmp_path / "a")
    b, _, _ = publish(
        tmp_path / "b", documents={1: controls.document(printed_total=controls.field("0.00"))}
    )
    result, code = compare(a, b)
    assert code == 0 and result["compatible"] and result["quality_gate"] == "not_assessed"
    exact = next(x for x in result["deltas"]["counts"] if x["name"] == "exact_document")
    assert exact["delta_correct"] == -1
    assert result["deltas"]["cases"][0]["field_changes"]


@pytest.mark.parametrize("mutation", ["source", "label", "family", "source_kind", "smoke"])
def test_independent_different_case_identities_are_incompatible(tmp_path, mutation):
    a, _, _ = publish(tmp_path / "a")
    changes = {
        "source": {"source_sha256": "f" * 64},
        "family": {"family": "different"},
        "source_kind": {"source_kind": "scanned"},
        "smoke": {"smoke": False},
        "label": {},
    }
    b, _, _ = publish(
        tmp_path / "b",
        case_changes=changes[mutation],
        label_suffix=b"\n" if mutation == "label" else b"",
    )
    result, code = compare(a, b)
    assert code == 2 and not result["compatible"] and result["reasons"] and result["deltas"] is None


@pytest.mark.parametrize(
    "mutation", ["raw_hash", "summary_hash", "run_id", "path_escape", "missing_report"]
)
def test_corrupt_packs_fail_safely(tmp_path, mutation):
    root, ready, _ = publish(tmp_path)
    if mutation == "raw_hash":
        path = root / (ready["report_artifact_id"] + ".json")
        path.chmod(0o600)
        path.write_text("{}")
    elif mutation == "summary_hash":
        path = root / "report-v1.json"
        path.chmod(0o600)
        path.write_text("{}")
    elif mutation == "missing_report":
        (root / (ready["report_artifact_id"] + ".json")).unlink()
    else:
        if mutation == "run_id":
            ready["run_id"] = str(uuid4())
        else:
            ready["files"]["../outside"] = "0" * 64
        (root / "READY.json").chmod(0o600)
        (root / "READY.json").write_bytes(encoded(ready))
    with pytest.raises(ev.ReportError) as failure:
        compare(root, root)
    assert failure.value.exit_code == 1
    assert "/" not in str(failure.value) and "Traceback" not in str(failure.value)


def test_wrong_requested_run_id_is_explained(tmp_path):
    root, ready, _ = publish(tmp_path)
    result, code = ev.compare_runs(root, root, uuid4(), UUID(ready["run_id"]))
    assert code == 2 and not result["compatible"] and "baseline_run_id" in result["reasons"]
    assert result["deltas"] is None


def test_partial_publication_never_has_outer_ready(tmp_path, monkeypatch):
    profile = bundle(tmp_path / "inputs")
    original = api.evaluate_saved

    def interrupted(*a, **k):
        original(*a, **k)
        raise RuntimeError("injected publication interruption")

    monkeypatch.setattr(api, "evaluate_saved", interrupted)
    with pytest.raises(ev.ReportError):
        ev.evaluate_retained(tmp_path / "inputs", tmp_path / "output", "dev", profile)
    assert (tmp_path / "output/score-v1/READY.json").exists()
    assert not (tmp_path / "output/READY.json").exists()
    with pytest.raises(ev.ReportError):
        ev.evaluate_retained(tmp_path / "inputs", tmp_path / "output", "dev", profile)


def test_cli_eval_and_compare_use_explicit_ids_and_roots(tmp_path, capsys):
    bundle(tmp_path / "inputs")
    assert (
        cli.main(
            [
                "eval",
                "--split",
                "dev",
                "--config",
                str(RULES),
                "--input",
                str(tmp_path / "inputs"),
                "--output",
                str(tmp_path / "run"),
            ]
        )
        == 0
    )
    ready = json.loads(capsys.readouterr().out)
    assert ready["version"] == "extract-retained-report-v1"
    args = [
        "compare",
        "--baseline",
        ready["run_id"],
        "--candidate",
        ready["run_id"],
        "--baseline-dir",
        str(tmp_path / "run"),
        "--candidate-dir",
        str(tmp_path / "run"),
    ]
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["compatible"]
    assert cli.main(["compare"]) == 2


@pytest.mark.parametrize("version", ["scorer_version", "label_version"])
def test_unknown_semantics_reject_before_deltas(tmp_path, version):
    root, ready, _ = publish(tmp_path)
    name = ready["report_artifact_id"] + ".json"
    path = root / name
    value = json.loads(path.read_text())
    value[version] = "unsupported-v999"
    path.chmod(0o600)
    path.write_bytes(encoded(value))
    ready["files"][name] = digest(path.read_bytes())
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(encoded(ready))
    result, code = compare(root, root)
    assert code == 2 and result["reasons"] == [version] and result["deltas"] is None


def test_different_selected_splits_reject_before_deltas(tmp_path):
    profile = bundle(tmp_path / "inputs")
    ev.evaluate_retained(tmp_path / "inputs", tmp_path / "dev", "dev", profile)
    ev.evaluate_retained(tmp_path / "inputs", tmp_path / "smoke", "smoke", profile)
    result, code = compare(tmp_path / "dev", tmp_path / "smoke")
    assert code == 2 and "split" in result["reasons"] and result["deltas"] is None


@pytest.mark.parametrize("member", ["input-manifest.json", "predictions.json"])
def test_rehashed_false_provenance_is_rejected(tmp_path, member):
    root, ready, _ = publish(tmp_path)
    name = "score-v1/" + member
    path = root / name
    value = json.loads(path.read_text())
    if member == "input-manifest.json":
        value["code_identity"] = "wrong-code"
    else:
        value[0]["duration"] = 12.5
    path.chmod(0o600)
    path.write_bytes(encoded(value))
    ready["files"][name] = digest(path.read_bytes())
    (root / "READY.json").chmod(0o600)
    (root / "READY.json").write_bytes(encoded(ready))
    with pytest.raises(ev.ReportError, match="invalid_report_provenance"):
        compare(root, root)


@pytest.mark.parametrize("member", ["report-v1.json", "score-v1"])
def test_symlinked_member_or_base_is_rejected(tmp_path, member):
    root, _, _ = publish(tmp_path)
    path = root / member
    outside = tmp_path / "outside"
    path.rename(outside)
    path.symlink_to(outside, target_is_directory=outside.is_dir())
    with pytest.raises(ev.ReportError, match="invalid_report_member"):
        compare(root, root)


def test_missing_ready_is_incomplete_not_a_comparable_run(tmp_path):
    root, ready, _ = publish(tmp_path)
    (root / "READY.json").unlink()
    with pytest.raises(ev.ReportError):
        ev.compare_runs(root, root, UUID(ready["run_id"]), UUID(ready["run_id"]))


def test_version_provenance_changes_are_visible_and_resource_zero_is_measured(tmp_path):
    from extraction_workbench.contracts import VersionManifest

    a, _, _ = publish(tmp_path / "a")
    manifest = VersionManifest.model_validate_json(
        json.dumps(
            dict(
                pipeline_id="e" * 64,
                identities=[
                    dict(component=c, version="changed-v1", content_sha256=None)
                    for c in ["model", "prompt", "normalizer"]
                ],
            )
        )
    )
    b, _, _ = publish(tmp_path / "b", prediction_changes={"version_manifest": manifest})
    result, code = compare(a, b)
    assert code == 0 and result["compatible"]
    identities = result["changes"]["provenance"][0]["candidate"]["version_manifest"]["identities"]
    assert {x["component"] for x in identities} == {"model", "prompt", "normalizer"}
    resources = result["deltas"]["resources"]
    assert resources["duration_seconds"]["delta_known_total"] == 0.0
    assert resources["input_tokens"]["delta_known_total"] == 0
    assert resources["output_tokens"]["delta_known_total"] is None


def test_unsupported_fill_and_reordered_distinct_rows_keep_frozen_results(tmp_path):
    expected = controls.document(
        rows=[controls.row("A", "20.00", 0), controls.row("B", "30.00", 1)]
    )
    wrong = controls.document(
        printed_tax=controls.field("0.00"),
        rows=[controls.row("B", "30.00", 0), controls.row("A", "20.00", 1)],
    )
    root, ready, code = publish(tmp_path, expected=expected, documents={1: wrong})
    raw = json.loads((root / (ready["report_artifact_id"] + ".json")).read_text())
    assert code == 1 and report(root)["unsupported_fills"] == raw["unsupported_fills"] == 1
    assert report(root)["cases"] == raw["cases"]


def report_drill(output):
    """Finite synthetic CLI evidence; no extraction, runtime, provider or existing corpus."""
    output = output.resolve()
    output.mkdir(mode=0o700)
    commands = []

    def run(name, args, expected_exit):
        proc = subprocess.run(
            [sys.executable, "-m", "extraction_workbench.cli", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        (output / (name + ".stdout.json")).write_text(proc.stdout)
        (output / (name + ".stderr.txt")).write_text(proc.stderr)
        commands.append(
            dict(name=name, argv=args, expected_exit=expected_exit, actual_exit=proc.returncode)
        )
        assert proc.returncode == expected_exit, (name, proc.returncode, proc.stderr)
        return json.loads(proc.stdout or proc.stderr)

    states = (
        "succeeded",
        "succeeded",
        "failed",
        "unavailable",
        "interrupted",
        "unsupported",
        "missing_prediction",
    )
    wrong = controls.document(printed_total=controls.field("0.00"))
    settings = [
        ("baseline", dict(states=states), 3),
        ("candidate", dict(states=states, documents={1: wrong}, code="synthetic-changed-code"), 3),
        ("correct", {}, 0),
        ("wrong", dict(documents={1: wrong}), 1),
        (
            "incompatible",
            dict(
                states=states, case_changes=lambda i: {"source_sha256": "f" * 64} if i == 1 else {}
            ),
            3,
        ),
    ]
    receipts = {}
    for name, options, expected in settings:
        bundle(output / (name + "-input"), **options)
        receipts[name] = run(
            name + "-eval",
            [
                "eval",
                "--split",
                "dev",
                "--config",
                str(RULES),
                "--input",
                str(output / (name + "-input")),
                "--output",
                str(output / name),
            ],
            expected,
        )

    def comparison(name, candidate, expected):
        return run(
            name,
            [
                "compare",
                "--baseline",
                receipts["baseline"]["run_id"],
                "--candidate",
                receipts[candidate]["run_id"],
                "--baseline-dir",
                str(output / "baseline"),
                "--candidate-dir",
                str(output / candidate),
            ],
            expected,
        )

    before = {name: fingerprint(output / name) for name, _, _ in settings}
    same = comparison("same-run", "baseline", 0)
    changed = comparison("changed-run", "candidate", 0)
    mismatch = comparison("mismatched-source", "incompatible", 2)
    assert all(
        x["delta_correct"] in {0, None} and x["delta_denominator"] == 0
        for x in same["deltas"]["counts"]
    )
    assert same["changes"] == {} and changed["changes"]["code_identity"]
    assert mismatch["deltas"] is None and "case_membership" in mismatch["reasons"]
    assert all(before[name] == fingerprint(output / name) for name, _, _ in settings)
    shutil.copytree(output / "baseline", output / "corrupt")
    receipts["corrupt"] = receipts["baseline"]
    corrupt = output / "corrupt/report-v1.json"
    corrupt.chmod(0o600)
    corrupt.write_text("{}")
    comparison("corrupt-report", "corrupt", 1)
    (output / "commands.json").write_bytes(encoded(commands))
    ready = dict(
        version="extract-report-drill-v1",
        command_count=len(commands),
        all_expected_exits=True,
        synthetic_only=True,
        quality_gate="not_assessed",
        proposal_only=True,
        approval_available=False,
        run_ids={
            name: receipt["run_id"] for name, receipt in receipts.items() if name != "corrupt"
        },
        files=fingerprint(output),
        code_sha256={
            name: digest((ROOT / "src/extraction_workbench" / name).read_bytes())
            for name in ["evaluation.py", "cli.py"]
        },
        support_sha256=digest(Path(__file__).read_bytes()),
        lock_sha256=digest((ROOT / "uv.lock").read_bytes()),
    )
    (output / "READY.json").write_bytes(encoded(ready))
    print(
        json.dumps(
            dict(
                command_count=len(commands),
                all_expected_exits=True,
                synthetic_only=True,
                quality_gate="not_assessed",
                output=str(output),
            )
        ),
        flush=True,
    )
    return ready


def test_saved_synthetic_drill_retains_commands_and_hashes(tmp_path):
    output = tmp_path / "drill"
    ready = report_drill(output)
    assert ready["command_count"] == 9 and ready["synthetic_only"]
    assert all(digest((output / name).read_bytes()) == sha for name, sha in ready["files"].items())
    assert len(report(output / "baseline")["cases"]) == 7
    assert len(report(output / "candidate")["cases"]) == 7
    with pytest.raises(FileExistsError):
        report_drill(output)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="T034 finite synthetic saved-report comparison drill"
    )
    parser.add_argument("--drill", required=True, type=Path)
    report_drill(parser.parse_args().drill)
