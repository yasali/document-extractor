"""Temporary synthetic fixture checks; learner visual acceptance remains separate."""

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pdfplumber
import pytest
from PIL import Image

from extraction_workbench.fixtures import FixtureError, generate, load_config

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/fixtures-initial.toml"


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    output = tmp_path_factory.mktemp("fixture-check") / "dataset"
    manifest = generate(CONFIG, output)
    return output, manifest


def labels(output, record):
    return json.loads((output / "private-labels" / f"{record['record_id']}.json").read_text())


def test_initial_config_has_only_twelve_development_cases_and_ten_smoke():
    config = load_config(CONFIG)
    assert len(config.cases) == 12
    assert sum(case.smoke for case in config.cases) == 10
    assert len({case.family for case in config.cases}) == 4
    assert {case.split for case in config.cases} == {"development"}


def test_generation_is_byte_reproducible_and_has_distinct_sources(corpus, tmp_path):
    output, first = corpus
    second = generate(CONFIG, tmp_path / "second")
    assert first == second
    assert len({row["source"]["sha256"] for row in first["records"]}) == 12
    assert first["smoke_record_ids"] == [f"dev-{n:03}" for n in range(1, 11)]
    assert (output / "READY").read_text().strip() == hashlib.sha256(
        (output / "manifest.json").read_bytes()
    ).hexdigest()


def test_all_public_artifacts_match_hash_size_and_lineage(corpus):
    output, manifest = corpus
    for record in manifest["records"]:
        source = record["source"]
        for artifact in [source, *record["previews"]]:
            content = (output / artifact["path"]).read_bytes()
            assert hashlib.sha256(content).hexdigest() == artifact["sha256"]
            assert len(content) == artifact["byte_count"]
        for preview in record["previews"]:
            assert preview["parent_sha256"] == source["sha256"]
            assert (preview["family"], preview["split"]) == (record["family"], record["split"])
        assert (
            hashlib.sha256(
                (output / "private-labels" / f"{record['record_id']}.json").read_bytes()
            ).hexdigest()
            == record["observable_labels_sha256"]
        )


def test_public_manifest_contains_provenance_without_answer_fields(corpus):
    _, manifest = corpus
    forbidden = {"value", "raw_text", "expected", "fields", "line_items", "status"}

    def walk(value):
        if isinstance(value, dict):
            assert not forbidden.intersection(value)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(manifest)
    assert manifest["label_access"] == "procedural_development_only"


def test_pdf_sources_open_with_expected_pages_and_scan_has_no_text_layer(corpus):
    output, manifest = corpus
    for index, record in enumerate(manifest["records"], start=1):
        if record["source"]["media_type"] != "application/pdf":
            with Image.open(output / record["source"]["path"]) as image:
                assert image.format in {"PNG", "JPEG"}
            continue
        with pdfplumber.open(output / record["source"]["path"]) as pdf:
            assert len(pdf.pages) == record["page_count"]
            texts = [page.extract_text() or "" for page in pdf.pages]
            if index == 3:
                assert texts == [""]
                assert record["scan_transforms"][0]["operation"] == "rasterize"
            else:
                assert all("Page" in text for text in texts)
                assert record["record_id"] not in "\n".join(texts)


def test_labels_keep_missing_zero_ambiguous_wrong_and_unreadable_distinct(corpus):
    output, manifest = corpus
    cases = [labels(output, record) for record in manifest["records"]]
    missing = cases[4]["fields"]["printed_tax"]
    assert missing == {"status": "missing", "value": None, "raw_text": None, "evidence": []}
    assert cases[5]["fields"]["printed_tax"]["value"] == "0.00"
    assert cases[6]["fields"]["document_date"]["status"] == "ambiguous"
    assert cases[6]["fields"]["document_date"]["value"] is None
    assert cases[7]["fields"]["printed_total"]["value"] == "999.00"
    unreadable = cases[9]["fields"]["printed_total"]
    assert unreadable["status"] == "unreadable"
    assert unreadable["value"] is None and unreadable["raw_text"] is None
    assert unreadable["evidence"]
    assert "latent" not in json.dumps(cases[9])
    assert "120.00" not in json.dumps(cases[9])
    assert cases[10]["fields"]["printed_total"]["raw_text"] == "120,00"
    assert cases[10]["fields"]["printed_total"]["value"] == "120.00"
    assert cases[11]["fields"]["printed_total"]["value"] == "-120.00"


def test_all_visible_labels_have_valid_page_boxes_and_multi_page_rows(corpus):
    output, manifest = corpus
    for record in manifest["records"]:
        data = labels(output, record)
        for field in data["fields"].values():
            if field["status"] == "missing":
                continue
            assert field["evidence"]
            for box in field["evidence"]:
                assert 1 <= box["page_number"] <= record["page_count"]
                x0, y0, x1, y1 = box["canonical_bbox"]
                assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
    data = labels(output, manifest["records"][8])
    assert data["fields"]["line_items.0.description"]["evidence"][0]["page_number"] == 1
    assert data["fields"]["line_items.1.description"]["evidence"][0]["page_number"] == 2
    assert len(data["fields"]["document_number"]["evidence"]) == 2


def test_existing_destination_is_never_overwritten(corpus):
    output, manifest = corpus
    before = (output / "manifest.json").read_bytes()
    with pytest.raises(FixtureError, match="fixture_output_exists"):
        generate(CONFIG, output)
    assert (output / "manifest.json").read_bytes() == before
    assert json.loads(before) == manifest


def test_native_evidence_crops_contain_the_printed_label_text(corpus):
    output, manifest = corpus
    for record in manifest["records"]:
        if record["source_format"] != "native_pdf":
            continue
        data = labels(output, record)
        with pdfplumber.open(output / record["source"]["path"]) as pdf:
            for item in data["fields"].values():
                if item["raw_text"] is None:
                    continue
                for evidence in item["evidence"]:
                    page = pdf.pages[evidence["page_number"] - 1]
                    x0, y0, x1, y1 = evidence["canonical_bbox"]
                    crop = page.crop(
                        (x0 * page.width, y0 * page.height, x1 * page.width, y1 * page.height)
                    )
                    assert item["raw_text"] in (crop.extract_text() or "")


def test_private_outputs_have_private_permissions(corpus):
    output, _ = corpus
    for path in (output, output / "private-labels", output / "review/index.html"):
        assert path.stat().st_mode & 0o077 == 0


def test_reference_mismatch_retains_partial_output_without_ready(tmp_path):
    reference = tmp_path / "reference.json"
    reference.write_text("{}")
    output = tmp_path / "rejected"
    with pytest.raises(FixtureError, match="fixture_reference_mismatch"):
        generate(CONFIG, output, reference_manifest=reference)
    assert output.is_dir()
    assert not (output / "READY").exists()
    assert not (output / "manifest.json").exists()


def test_checked_in_reference_matches_current_generator_and_outputs(tmp_path):
    reference = ROOT / "data/manifests/extract-initial.json"
    actual = generate(CONFIG, tmp_path / "verified", reference_manifest=reference)
    assert actual == json.loads(reference.read_text())


def test_module_help_is_available_and_cli_rejects_output_outside_project_var(tmp_path):
    help_result = subprocess.run(
        [sys.executable, "-m", "extraction_workbench.fixtures", "--help"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert help_result.returncode == 0 and "--output" in help_result.stdout
    rejected = subprocess.run(
        [
            sys.executable,
            "-m",
            "extraction_workbench.fixtures",
            "--config",
            str(CONFIG),
            "--output",
            str(tmp_path / "outside"),
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert rejected.returncode == 2
    assert not (tmp_path / "outside").exists()


@pytest.mark.parametrize(
    "old,new",
    [
        ('split = "development"', 'split = "held_out"'),
        ("smoke = true", "smoke = false"),
        ('family = "dev-a"', 'family = "unknown"'),
    ],
)
def test_config_rejects_undeclared_split_smoke_and_family(tmp_path, old, new):
    path = tmp_path / "bad.toml"
    path.write_text(CONFIG.read_text().replace(old, new, 1))
    with pytest.raises(FixtureError, match="invalid_fixture_config"):
        load_config(path)


def test_label_generation_does_not_import_extraction_normalization_or_scoring():
    tree = ast.parse((ROOT / "src/extraction_workbench/fixtures.py").read_text())
    imports = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    imports += [
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    ]
    assert not any(
        any(part in name for part in ("normalization", "mapping", "evaluation")) for name in imports
    )


def test_fault_payloads_are_separate_from_business_sources_and_review_pack_exists(corpus):
    output, manifest = corpus
    assert len(manifest["records"]) == 12
    payloads = list((output / "faults").glob("*.txt"))
    assert len(payloads) == 3
    assert (output / "review/index.html").is_file()
    review = (output / "review/index.html").read_text()
    assert all(record["record_id"] in review for record in manifest["records"])
    assert "<script" not in review
