"""T036 software controls. Every label/layout/attestation here is fabricated in temp dirs.

No actual protected source, private location, independent label or boundary is inspected.
"""

import hashlib
import json
from pathlib import Path

import pytest

from extraction_workbench import corpus, fixtures

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/fixtures-full-dev.toml"
INITIAL = ROOT / "configs/fixtures-initial.toml"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_bytes(fixtures._json(value))
    return path


def layout():
    # Software-test-only arbitrary text; no production protected-family layout/default.
    return {
        "schema_version": "extract-layout-v1",
        "row_count": 0,
        "fields": {
            "document_type": {"status": "extracted", "raw_text": "INVOICE", "value": "invoice"},
            "vendor_name": {
                "status": "extracted",
                "raw_text": "<b>TEST</b>",
                "value": "<b>TEST</b>",
            },
            "document_number": {
                "status": "extracted",
                "raw_text": "CONTROL 1",
                "value": "CONTROL 1",
            },
            "document_date": {"status": "ambiguous", "raw_text": "01/02/2026", "value": None},
            "currency": {"status": "extracted", "raw_text": "USD", "value": "USD"},
            "printed_subtotal": {"status": "extracted", "raw_text": "1.00", "value": "1.00"},
            "printed_tax": {"status": "missing", "raw_text": None, "value": None},
            "printed_total": {"status": "unreadable", "raw_text": None, "value": None},
        },
        "placements": [
            {"role": role, "page_number": 1, "x": 40, "y": 780 - i * 40, "font_size": 12}
            for i, role in enumerate(
                (
                    "document_type",
                    "vendor_name",
                    "document_number",
                    "document_date",
                    "currency",
                    "printed_subtotal",
                    "printed_total",
                )
            )
        ],
        "captions": [
            {"text": "SOFTWARE CONTROL", "page_number": 1, "x": 300, "y": 780, "font_size": 10}
        ],
        "page_count": 1,
    }


def test_config_has_68_additions_without_smoke_or_initial_replacement():
    config = corpus.load_dev_config(CONFIG)
    assert len(config.cases) == 68
    assert [case.record_id for case in config.cases] == [f"dev-{i:03}" for i in range(13, 81)]
    assert len({case.seed for case in config.cases}) == 68
    initial = fixtures.load_config(INITIAL)
    for family in ("dev-a", "dev-b", "dev-c", "dev-d"):
        cases = [c for c in (*initial.cases, *config.cases) if c.family == family]
        assert len(cases) == 20
        assert sum(c.source_format == "native_pdf" for c in cases) == 10
        assert not any(c.smoke for c in config.cases)


@pytest.mark.parametrize("change", ["id", "seed", "smoke", "variant", "distribution", "unknown"])
def test_config_rejects_scope_changes(tmp_path, change):
    text = CONFIG.read_text()
    if change == "id":
        text = text.replace("dev-013", "dev-001", 1)
    elif change == "seed":
        seeds = [line for line in text.splitlines() if line.startswith("seed =")]
        text = text.replace(seeds[1], seeds[0], 1)
    elif change == "smoke":
        text = text.replace("smoke = false", "smoke = true", 1)
    elif change == "variant":
        text = text.replace('variant = "ordinary"', 'variant = "invented"', 1)
    elif change == "distribution":
        text = text.replace('source_format = "native_pdf"', 'source_format = "png"', 1)
    else:
        text = "unexpected = true\n" + text
    path = tmp_path / "bad.toml"
    path.write_text(text)
    with pytest.raises(corpus.CorpusError, match="invalid_dev_config"):
        corpus.load_dev_config(path)


@pytest.fixture(scope="module")
def development(tmp_path_factory):
    root = tmp_path_factory.mktemp("corpus-controls")
    initial_root = root / "initial"
    initial = fixtures.generate(INITIAL, initial_root)
    reference = write_json(root / "reference.json", initial)
    output = root / "development"
    result = corpus.generate_development(CONFIG, initial_root, output, reference=reference)
    return root, initial_root, initial, output, result, reference


def test_generation_preserves_initial_bytes_smoke_and_ready(development):
    _, initial_root, initial, output, result, _ = development
    assert result["status"] == "protected_unverified"
    assert result["quality_gate"] == "not_assessed"
    assert len(result["records"]) == 80
    assert result["records"][:12] == initial["records"]
    assert result["smoke_record_ids"] == initial["smoke_record_ids"]
    assert (output / "READY").read_text().strip() == digest((output / "manifest.json").read_bytes())
    assert result["lineage"]["initial_manifest_sha256"] == digest(
        (initial_root / "manifest.json").read_bytes()
    )
    for record in initial["records"]:
        for item in [record["source"], *record["previews"]]:
            assert (output / item["path"]).read_bytes() == (
                initial_root / item["path"]
            ).read_bytes()
        label = f"private-labels/{record['record_id']}.json"
        assert (output / label).read_bytes() == (initial_root / label).read_bytes()
    assert len({r["source"]["sha256"] for r in result["records"]}) == 80
    assert len(result["public_records"]) == 80
    assert result["review"]["visual_review"] == "unreviewed"
    # Source review contains no label links/expected bodies. Private audit is explicitly separate.
    gallery = (output / "review/index.html").read_text()
    assert "private-labels" not in gallery and "Expected value" not in gallery
    assert gallery.count("<article ") == 80
    assert (output / "learner-review/index.html").is_file()
    for record in result["records"][12:]:
        assert (
            digest((output / f"private-labels/{record['record_id']}.json").read_bytes())
            == (record["observable_labels_sha256"])
        )
        assert record["generator_sha256"] == result["generator_sha256"]
        assert record["scan_transforms"] or record["source_format"] == "native_pdf"


def test_frozen_initial_generator_and_reference_identity():
    reference = json.loads((ROOT / "data/manifests/extract-initial.json").read_text())
    assert digest(Path(fixtures.__file__).read_bytes()) == reference["generator_sha256"]
    assert digest(Path(fixtures.__file__).read_bytes()) == (
        "73843863e7372bd55f8caa7551fe785b28fa269766d2feab97b8d660fd1e53c8"
    )


def test_reused_generation_root_is_rejected_without_changes(development):
    _, initial_root, _, output, _, reference = development
    before = (output / "READY").read_bytes()
    with pytest.raises(corpus.CorpusError, match="output_exists"):
        corpus.generate_development(CONFIG, initial_root, output, reference=reference)
    assert (output / "READY").read_bytes() == before


@pytest.mark.parametrize("change", ["ready", "label", "source", "symlink", "reference"])
def test_changed_initial_cannot_publish(tmp_path, development, change):
    import shutil

    _, original, initial, _, _, reference = development
    clone = tmp_path / "initial"
    shutil.copytree(original, clone)
    if change == "ready":
        (clone / "READY").write_text("0" * 64 + "\n")
    elif change == "label":
        (clone / "private-labels/dev-001.json").write_text("{}")
    elif change == "source":
        (clone / initial["records"][0]["source"]["path"]).write_bytes(b"changed")
    elif change == "symlink":
        target = clone / initial["records"][0]["source"]["path"]
        target.unlink()
        target.symlink_to(original / initial["records"][0]["source"]["path"])
    else:
        reference = write_json(tmp_path / "different-reference.json", {})
    output = tmp_path / "not-ready"
    with pytest.raises(corpus.CorpusError):
        corpus.generate_development(CONFIG, clone, output, reference=reference)
    assert not (output / "READY").exists()


def test_generic_layout_renders_explicit_facts_and_canonical_marks(tmp_path):
    value = layout()
    value["placements"][1]["font_size"] = 24
    result = corpus.render_layout(value, tmp_path / "layout")
    labels = json.loads((tmp_path / "layout/private-labels.json").read_text())
    assert labels["fields"]["printed_tax"]["evidence"] == []
    assert labels["fields"]["printed_total"]["raw_text"] is None
    assert len(labels["fields"]["printed_total"]["evidence"]) == 1
    assert labels["fields"]["document_date"]["value"] is None
    assert labels["fields"]["vendor_name"]["value"] == "<b>TEST</b>"
    box = labels["fields"]["vendor_name"]["evidence"][0]["canonical_bbox"]
    assert box[3] - box[1] == pytest.approx((24 + 24 * 0.3) / 841.8897637795277)
    assert result["page_count"] == 1
    assert len(result["previews"]) == 1
    assert result["observable_labels_sha256"] == digest(
        (tmp_path / "layout/private-labels.json").read_bytes()
    )
    assert (tmp_path / "layout/READY").is_file()


@pytest.mark.parametrize(
    "change",
    [
        "extra",
        "missing_role",
        "value",
        "raw",
        "placement",
        "duplicate",
        "page",
        "outside",
        "text",
        "rows",
        "nan",
    ],
)
def test_generic_layout_is_finite_and_explicit(tmp_path, change):
    value = layout()
    if change == "extra":
        value["download_url"] = "https://invalid.example/"
    elif change == "missing_role":
        del value["fields"]["vendor_name"]
    elif change == "value":
        value["fields"]["printed_tax"]["value"] = "0.00"
    elif change == "raw":
        value["fields"]["printed_total"]["raw_text"] = "hidden value"
    elif change == "placement":
        value["placements"].pop()
    elif change == "duplicate":
        value["placements"].append(value["placements"][0])
    elif change == "page":
        value["placements"][0]["page_number"] = 2
    elif change == "outside":
        value["placements"][0]["x"] = 590
    elif change == "text":
        value["fields"]["vendor_name"]["raw_text"] = "A" * 600
    elif change == "rows":
        value["row_count"] = 21
    else:
        value["placements"][0]["x"] = float("nan")
    with pytest.raises(corpus.CorpusError, match="invalid_layout"):
        corpus.render_layout(value, tmp_path / "bad")
    assert not (tmp_path / "bad/READY").exists()


def fake_export():
    """Forty fabricated PUBLIC records; never actual protected preparation evidence."""
    records = []
    for i in range(40):
        family = "held-e" if i < 20 else "held-f"
        sha = digest(f"fabricated-source-{i}".encode())
        records.append(
            {
                "record_id": f"control-{i:03}",
                "family": family,
                "split": "held_out",
                "source_format": "native_pdf" if i % 20 < 10 else "raster_pdf",
                "document_type": "invoice",
                "page_count": 1,
                "source_sha256": sha,
                "observable_labels_sha256": digest(f"fabricated-label-{i}".encode()),
                "private_provenance_sha256": digest(f"fabricated-provenance-{i}".encode()),
                "derivatives": [
                    {
                        "derivative_id": f"control-{i:03}:page:1",
                        "page_number": 1,
                        "sha256": digest(f"fabricated-preview-{i}".encode()),
                        "parent_sha256": sha,
                        "family": family,
                        "split": "held_out",
                    }
                ],
            }
        )
    return {
        "schema_version": "extract-protected-public-v1",
        "runtime": {
            "python": "3.12.14",
            "reportlab": "4.4.0",
            "pillow": "12.0.0",
            "pypdfium2": "5.0.0",
        },
        "records": records,
        "generator_sha256": digest(b"software-control-generator"),
        "configuration_sha256": digest(b"private-software-control-config"),
        "private_manifest_sha256": digest(b"private-software-control-manifest"),
        "boundary": {
            "schema_version": "extract-boundary-attestation-v1",
            "operator": "control-operator",
            "restricted_principal": "control-restricted",
            "ordinary_principal": "control-ordinary",
            "policy": "separate_environment",
            "observation": "ordinary_denied_restricted_allowed",
            "execution_kind": "learner_observed_external",
            "canary_receipt_sha256": digest(b"fabricated-canary-receipt"),
            "policy_receipt_sha256": digest(b"fabricated-policy-receipt"),
            "prepared_manifest_sha256": digest(b"private-software-control-manifest"),
            "attested_at": "2026-10-22T12:00:00Z",
        },
    }


def review(development):
    _, _, _, output, result, _ = development
    return {
        "schema_version": "extract-corpus-review-v1",
        "manifest_sha256": digest((output / "manifest.json").read_bytes()),
        "reviewer": "software-control-reviewer",
        "visual_review": "accepted",
        "source_record_ids": [r["record_id"] for r in result["records"]],
        "labels_and_overlays_reviewed": True,
        "reviewed_at": "2026-10-22T12:00:00Z",
    }


def test_public_full_validation_counts_lineage_and_trust_limit(tmp_path, development):
    _, _, _, dev, result, _ = development
    exported = write_json(tmp_path / "public.json", fake_export())
    reviewed = write_json(tmp_path / "review.json", review(development))
    out = tmp_path / "full"
    full = corpus.assemble_full(dev, exported, reviewed, out)
    assert len(full["records"]) == 120
    assert full["preparation"] == "attested_complete"
    assert full["quality_gate"] == "not_assessed"
    assert full["access_control_verification"] == "external_learner_attestation_only"
    assert full["smoke_record_ids"] == result["smoke_record_ids"]
    assert (out / "READY").read_text().strip() == digest((out / "manifest.json").read_bytes())
    assert "private-labels" not in json.dumps(full)
    assert "seed" not in json.dumps(full["records"][80:])
    with pytest.raises(corpus.CorpusError, match="output_exists"):
        corpus.assemble_full(dev, exported, reviewed, out)


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate_id",
        "duplicate_source",
        "cross_family",
        "cross_split",
        "wrong_parent",
        "duplicate_derivative",
        "page",
        "private_field",
        "missing_boundary",
        "unverified_boundary",
        "same_principal",
        "boundary_binding",
        "distribution",
        "hash",
    ],
)
def test_public_export_rejects_incomplete_aliases_leaks_and_false_structure(
    tmp_path, development, change
):
    value = fake_export()
    r = value["records"][0]
    if change == "missing":
        value["records"].pop()
    elif change == "duplicate_id":
        r["record_id"] = value["records"][1]["record_id"]
    elif change == "duplicate_source":
        r["source_sha256"] = value["records"][1]["source_sha256"]
    elif change == "cross_family":
        r["derivatives"][0]["family"] = "held-f"
    elif change == "cross_split":
        r["split"] = "development"
    elif change == "wrong_parent":
        r["derivatives"][0]["parent_sha256"] = "0" * 64
    elif change == "duplicate_derivative":
        r["derivatives"][0]["derivative_id"] = value["records"][1]["derivatives"][0][
            "derivative_id"
        ]
    elif change == "page":
        r["derivatives"][0]["page_number"] = 2
    elif change == "private_field":
        r["seed"] = 123  # Export must not carry private regenerative details.
    elif change == "missing_boundary":
        del value["boundary"]
    elif change == "unverified_boundary":
        value["boundary"]["observation"] = "not_checked"
    elif change == "same_principal":
        value["boundary"]["ordinary_principal"] = value["boundary"]["restricted_principal"]
    elif change == "boundary_binding":
        value["boundary"]["prepared_manifest_sha256"] = "0" * 64
    elif change == "distribution":
        r["source_format"] = "png"
    else:
        r["observable_labels_sha256"] = "x" * 64
    exported = write_json(tmp_path / "public.json", value)
    reviewed = write_json(tmp_path / "review.json", review(development))
    out = tmp_path / "full"
    with pytest.raises(corpus.CorpusError):
        corpus.assemble_full(development[3], exported, reviewed, out)
    assert not (out / "READY").exists()


@pytest.mark.parametrize("change", ["missing", "hash", "unreviewed", "labels", "duplicate"])
def test_full_requires_hash_bound_actual_review_structure(tmp_path, development, change):
    value = review(development)
    if change == "missing":
        value["source_record_ids"].pop()
    elif change == "hash":
        value["manifest_sha256"] = "0" * 64
    elif change == "unreviewed":
        value["visual_review"] = "unreviewed"
    elif change == "labels":
        value["labels_and_overlays_reviewed"] = False
    else:
        value["source_record_ids"][-1] = value["source_record_ids"][0]
    with pytest.raises(corpus.CorpusError):
        corpus.assemble_full(
            development[3],
            write_json(tmp_path / "export.json", fake_export()),
            write_json(tmp_path / "review.json", value),
            tmp_path / "full",
        )


def test_changed_development_ready_rejected_without_label_access(tmp_path, development):
    import shutil

    clone = tmp_path / "dev"
    shutil.copytree(development[3], clone)
    (clone / "READY").write_text("0" * 64)
    with pytest.raises(corpus.CorpusError):
        corpus.assemble_full(
            clone,
            write_json(tmp_path / "export.json", fake_export()),
            write_json(tmp_path / "review.json", review(development)),
            tmp_path / "full",
        )


def test_bounded_public_input_and_no_extraction_dependency(tmp_path):
    path = tmp_path / "large.json"
    path.write_bytes(b" " * 4_194_305)
    with pytest.raises(corpus.CorpusError, match="input_limit"):
        corpus.read_public_export(path)
    import ast

    tree = ast.parse(Path(corpus.__file__).read_text())
    modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert not modules.intersection(
        {
            "extraction_workbench.evaluation",
            "extraction_workbench.normalization",
            "extraction_workbench.pipeline",
        }
    )


def fabricated_definition():
    """Only software controls. Contains no independently authored evaluation layouts."""
    cases = []
    for i in range(40):
        value = layout()
        value["fields"]["document_number"]["raw_text"] = f"CONTROL {i:03}"
        value["fields"]["document_number"]["value"] = f"CONTROL {i:03}"
        cases.append(
            {
                "record_id": f"control-{i:03}",
                "family": "held-e" if i < 20 else "held-f",
                "split": "held_out",
                "seed": i,
                "source_format": (
                    "native_pdf" if i % 20 < 10 else ["raster_pdf", "png", "jpeg"][i % 3]
                ),
                "document_type": "invoice",
                "layout": value,
            }
        )
    return {"schema_version": "extract-protected-definition-v1", "cases": cases}


@pytest.fixture(scope="module")
def protected_control(tmp_path_factory):
    root = tmp_path_factory.mktemp("fabricated-protected-controls")
    definition = write_json(root / "definition.json", fabricated_definition())
    output = root / "prepared"
    manifest = corpus.prepare_protected(definition, output)
    return root, output, manifest


def test_restricted_tool_roundtrip_with_fabricated_sources_only(tmp_path, protected_control):
    _, prepared, manifest = protected_control
    assert len(manifest["records"]) == 40
    assert manifest["boundary_status"] == "unverified"
    assert not (prepared / "public.json").exists()
    assert "private-definition" not in json.dumps(manifest["public_records"])
    boundary = fake_export()["boundary"]
    boundary["prepared_manifest_sha256"] = digest((prepared / "manifest.json").read_bytes())
    exported = corpus.export_protected(
        prepared, write_json(tmp_path / "boundary.json", boundary), tmp_path / "export"
    )
    assert len(exported.records) == 40
    assert corpus.read_public_export(tmp_path / "export/public.json") == exported
    text = (tmp_path / "export/public.json").read_text()
    assert "CONTROL 000" not in text and "seed" not in text
    assert "placements" not in text and "private-labels" not in text
    assert exported.private_manifest_sha256 == boundary["prepared_manifest_sha256"]
    assert (prepared / "learner-review/index.html").is_file()


@pytest.mark.parametrize("change", ["definition", "source", "label", "public_join"])
def test_restricted_export_cannot_adopt_changed_artifacts(tmp_path, protected_control, change):
    import shutil

    clone = tmp_path / "prepared"
    shutil.copytree(protected_control[1], clone)
    manifest = copy = json.loads((clone / "manifest.json").read_text())
    if change == "definition":
        (clone / "private-definition.json").write_text("{}")
    elif change == "source":
        (clone / manifest["records"][0]["source"]["path"]).write_bytes(b"wrong")
    elif change == "label":
        (clone / "private-labels/control-000.json").write_text("{}")
    else:
        copy["public_records"][0]["observable_labels_sha256"] = "0" * 64
        write_json(clone / "manifest.json", copy)
        (clone / "READY").write_text(digest((clone / "manifest.json").read_bytes()) + "\n")
    boundary = fake_export()["boundary"]
    boundary["prepared_manifest_sha256"] = digest((clone / "manifest.json").read_bytes())
    with pytest.raises(corpus.CorpusError):
        corpus.export_protected(
            clone, write_json(tmp_path / "boundary.json", boundary), tmp_path / "export"
        )
    assert not (tmp_path / "export/public.json").exists()


@pytest.mark.parametrize(
    "change", ["initial", "source", "preview", "overlay", "gallery", "public", "private_path"]
)
def test_assembly_rejects_tampered_development(tmp_path, development, change):
    import shutil

    clone = tmp_path / "development"
    shutil.copytree(development[3], clone)
    manifest = json.loads((clone / "manifest.json").read_text())
    if change == "initial":
        manifest["lineage"]["initial_manifest_sha256"] = "0" * 64
    elif change == "source":
        (clone / manifest["records"][12]["source"]["path"]).write_bytes(b"wrong")
    elif change == "preview":
        (clone / manifest["records"][12]["previews"][0]["path"]).write_bytes(b"wrong")
    elif change == "overlay":
        (clone / manifest["review"]["overlays"][0]["path"]).write_bytes(b"wrong")
    elif change == "gallery":
        (clone / "review/index.html").write_text("wrong")
    elif change == "public":
        manifest["public_records"][12]["observable_labels_sha256"] = "0" * 64
    else:
        manifest["records"][12]["source"]["path"] = "../outside"
    write_json(clone / "manifest.json", manifest)
    (clone / "READY").write_text(digest((clone / "manifest.json").read_bytes()) + "\n")
    reviewed = review(development)
    reviewed["manifest_sha256"] = digest((clone / "manifest.json").read_bytes())
    with pytest.raises(corpus.CorpusError):
        corpus.assemble_full(
            clone,
            write_json(tmp_path / "export.json", fake_export()),
            write_json(tmp_path / "review.json", reviewed),
            tmp_path / "full",
        )
    assert not (tmp_path / "full/READY").exists()


@pytest.mark.parametrize(
    "payload", [b'{"records":[],"records":[]}', b'{"records":NaN}', b"[]", b"{}", b"not json"]
)
def test_public_json_strictness(tmp_path, payload):
    path = tmp_path / "input.json"
    path.write_bytes(payload)
    with pytest.raises(corpus.CorpusError):
        corpus.read_public_export(path)


@pytest.mark.parametrize("relative", ["../escape", "/absolute", "inputs/../../escape"])
def test_member_path_traversal_is_rejected(tmp_path, relative):
    with pytest.raises(corpus.CorpusError, match="unsafe_member_path"):
        corpus._member(tmp_path, relative)


def test_cross_context_derivative_alias_is_rejected(tmp_path, development):
    value = fake_export()
    value["records"][0]["derivatives"][0]["sha256"] = development[4]["public_records"][0][
        "source_sha256"
    ]
    with pytest.raises(corpus.CorpusError, match="invalid_full_distribution_or_lineage"):
        corpus.assemble_full(
            development[3],
            write_json(tmp_path / "export.json", value),
            write_json(tmp_path / "review.json", review(development)),
            tmp_path / "full",
        )


def test_cli_has_finite_help_and_safe_errors(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr("sys.argv", ["corpus", "--help"])
    with pytest.raises(SystemExit) as error:
        corpus.main()
    assert error.value.code == 0
    assert "development" in capsys.readouterr().out
    monkeypatch.setattr(
        "sys.argv",
        [
            "corpus",
            "development",
            "--config",
            str(CONFIG),
            "--initial",
            str(tmp_path),
            "--output",
            str(tmp_path / "out"),
        ],
    )
    with pytest.raises(SystemExit) as error:
        corpus.main()
    assert error.value.code == 2
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("kind", ["definition", "boundary", "review"])
def test_cli_public_schemas_have_no_private_examples(capsys, monkeypatch, kind):
    monkeypatch.setattr("sys.argv", ["corpus", "schema", "--kind", kind])
    assert corpus.main() == 0
    value = json.loads(capsys.readouterr().out)
    assert value["type"] == "object"
    assert "CONTROL 000" not in json.dumps(value)


def test_generation_failure_retains_partial_root_without_ready(tmp_path, development, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("fabricated drawing failure")

    monkeypatch.setattr(corpus, "_publish_source", fail)
    out = tmp_path / "partial"
    with pytest.raises(corpus.CorpusError, match="development_generation_failed_partial_retained"):
        corpus.generate_development(CONFIG, development[1], out, reference=development[5])
    assert (out / "private-labels/dev-001.json").is_file()
    assert not (out / "READY").exists()
    with pytest.raises(corpus.CorpusError, match="output_exists"):
        corpus.generate_development(CONFIG, development[1], out, reference=development[5])
