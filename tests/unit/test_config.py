"""Configuration faults and inclusive limits; no real-provider readiness evidence."""

import copy
import hashlib
import json
import socket
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from extraction_workbench.config import ConfigurationError, ProcessingProfile, load_profile

ROOT = Path(__file__).resolve().parents[2]


def profile_data(mode="rules"):
    return tomllib.loads((ROOT / "configs" / f"extract-{mode}.toml").read_text())


def parse(data):
    # Match TOML's arrays through the strict JSON representation boundary.
    return ProcessingProfile.model_validate_json(json.dumps(data, allow_nan=False))


@pytest.mark.parametrize("mode", ["rules", "model"])
def test_checked_in_profile_is_explicit_and_immutable(mode):
    profile = load_profile(ROOT / "configs" / f"extract-{mode}.toml")
    assert profile.mode == mode
    assert profile.schema_version == "extract-v1"
    assert profile.limits.version == "extract-limits-v1"
    assert [(c.code, c.minor_units) for c in profile.conventions.currencies] == [
        ("USD", 2),
        ("EUR", 2),
        ("GBP", 2),
        ("SEK", 2),
    ]
    assert profile.conventions.currency_resolution == "source_only"
    assert profile.conventions.number_convention == "unambiguous_only"
    assert profile.conventions.date_convention == "unambiguous_only"
    with pytest.raises(ValidationError):
        profile.limits.max_pages = 9
    with pytest.raises(TypeError):
        profile.conventions.currencies[0] = profile.conventions.currencies[1]


def test_r7_and_u1_are_encoded_exactly():
    limits = load_profile(ROOT / "configs/extract-model.toml").limits
    assert limits.model_dump() == {
        "version": "extract-limits-v1",
        "max_upload_bytes": 20_000_000,
        "max_pages": 10,
        "render_dpi": 200,
        "max_page_pixels": 12_000_000,
        "max_pixel_side": 6000,
        "concurrent_attempts": 1,
        "concurrent_workers": 1,
        "page_deadline_seconds": 60.0,
        "orientation_trials": 4,
        "attempt_deadline_seconds": 900.0,
        "model_call_seconds": 90.0,
        "connect_seconds": 2.0,
        "write_seconds": 10.0,
        "pool_seconds": 2.0,
        "context_tokens": 4096,
        "output_reserve_tokens": 1024,
        "evidence_tokens_per_unit": 2000,
        "provider_response_bytes": 262_144,
        "shape_repairs_per_unit": 1,
        "max_vendor_characters": 512,
        "max_document_number_characters": 128,
        "max_description_characters": 4096,
        "max_raw_text_characters": 16_384,
        "max_page_characters": 200_000,
        "max_page_regions": 10_000,
        "max_page_tokens": 50_000,
        "max_document_rows": 1000,
    }


@pytest.mark.parametrize("key", list(profile_data()["limits"]))
def test_every_limit_is_required(key):
    data = profile_data()
    del data["limits"][key]
    with pytest.raises(ValidationError):
        parse(data)


@pytest.mark.parametrize("value", [0, -1, True, "10", 10.5, None])
def test_limits_reject_invalid_counts_without_coercion(value):
    data = profile_data()
    data["limits"]["max_pages"] = value
    with pytest.raises(ValidationError):
        parse(data)


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_toml_nonfinite_deadlines_fail_safely(tmp_path, value):
    original = (ROOT / "configs/extract-rules.toml").read_text()
    literal = "nan" if value != value else ("-inf" if value < 0 else "inf")
    path = tmp_path / "profile.toml"
    path.write_text(
        original.replace("page_deadline_seconds = 60.0", f"page_deadline_seconds = {literal}")
    )
    with pytest.raises(ConfigurationError, match="invalid profile"):
        load_profile(path)


@pytest.mark.parametrize(
    "key,value",
    [
        ("max_upload_bytes", 20_000_001),
        ("max_pages", 11),
        ("max_page_pixels", 12_000_001),
        ("max_pixel_side", 6001),
        ("max_vendor_characters", 513),
        ("max_document_number_characters", 129),
        ("max_description_characters", 4097),
        ("max_raw_text_characters", 16_385),
        ("max_page_characters", 200_001),
        ("max_page_regions", 10_001),
        ("max_page_tokens", 50_001),
        ("max_document_rows", 1001),
        ("orientation_trials", 5),
        ("shape_repairs_per_unit", 2),
        ("concurrent_attempts", 2),
        ("concurrent_workers", 2),
        ("page_deadline_seconds", 901.0),
        ("model_call_seconds", 901.0),
        ("connect_seconds", 91.0),
        ("write_seconds", 91.0),
        ("pool_seconds", 91.0),
        ("output_reserve_tokens", 4096),
        ("evidence_tokens_per_unit", 3073),
    ],
)
def test_inconsistent_or_raised_contract_caps_fail(key, value):
    data = profile_data()
    data["limits"][key] = value
    with pytest.raises(ValidationError):
        parse(data)


def test_source_and_render_caps_are_inclusive_and_fail_without_trimming():
    limits = load_profile(ROOT / "configs/extract-rules.toml").limits
    limits.require_source_fit(byte_count=20_000_000, page_count=10)
    limits.require_render_fit(width=6000, height=2000)
    for byte_count, page_count in [(20_000_001, 1), (1, 11), (0, 1), (True, 1)]:
        with pytest.raises(ConfigurationError):
            limits.require_source_fit(byte_count=byte_count, page_count=page_count)
    for width, height in [(6001, 1), (4000, 3001), (0, 1), (True, 1)]:
        with pytest.raises(ConfigurationError):
            limits.require_render_fit(width=width, height=height)


def test_prompt_fit_counts_whole_prompt_overhead_and_fresh_reserve():
    limits = load_profile(ROOT / "configs/extract-model.toml").limits
    limits.require_prompt_fit(
        rendered_prompt_tokens=3000, verified_overhead=72, evidence_tokens=2000
    )
    for counts in [
        (3001, 72, 2000),
        (3000, 73, 2000),
        (3000, 72, 2001),
        (3000, -1, 1),
        (True, 0, 1),
        (1, 0, 2),
    ]:
        with pytest.raises(ConfigurationError):
            limits.require_prompt_fit(
                rendered_prompt_tokens=counts[0],
                verified_overhead=counts[1],
                evidence_tokens=counts[2],
            )
    # The same check is needed for a repair; prior call capacity is never carried over.
    with pytest.raises(ConfigurationError):
        limits.require_prompt_fit(
            rendered_prompt_tokens=3100, verified_overhead=0, evidence_tokens=2000
        )


@pytest.mark.parametrize(
    "change",
    [
        {"currencies": [{"code": "USD", "minor_units": 3}]},
        {"currencies": [{"code": "USD", "minor_units": True}]},
        {"currencies": [{"code": "USD", "minor_units": 2}] * 2},
        {"currencies": []},
        {"currency_resolution": "locale"},
        {"number_convention": "guess"},
        {"date_convention": "locale"},
        {"default_currency": "USD"},
    ],
)
def test_conventions_cannot_guess_or_silently_change_scale(change):
    data = profile_data()
    data["conventions"].update(change)
    with pytest.raises(ValidationError):
        parse(data)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://example.com:11434",
        "http://localhost:11434",
        "http://127.0.0.1.evil.test",
        "http://user:secret@127.0.0.1:11434",
        "http://127.0.0.1:11434/?secret=yes",
        "http://127.0.0.1:11434/#secret",
        "http://127.0.0.1:11434/api/generate",
        "http://127.0.0.1:99999",
        "http://127.0.0.1:0",
        "file:///tmp/model",
        " http://127.0.0.1:11434",
    ],
)
def test_model_endpoint_is_an_explicit_numeric_loopback_origin(endpoint):
    data = profile_data("model")
    data["model"]["endpoint"] = endpoint
    with pytest.raises(ValidationError):
        parse(data)


def test_mode_provider_asset_and_unknown_setting_faults():
    original = profile_data("model")
    changes = [
        {"mode": "rules"},
        {"model": {"provider": "disabled"}},
        {"model": {**original["model"], "assets": []}},
        {"model": {**original["model"], "temperature": 0.7}},
        {"model": {**original["model"], "compatibility": "verified"}},
        {"ocr": {**original["ocr"], "nonlinear_unwarping": True}},
        {"routing": {**original["routing"], "minimum_printable_fraction": float("inf")}},
        {"unexpected": "secret"},
    ]
    for change in changes:
        data = {**original, **change}
        with pytest.raises(ValueError):
            parse(data)
    for path in ["~/model.json", "relative/model.json", "/tmp/../model.json", "/tmp/\x00secret"]:
        data = copy.deepcopy(original)
        data["model"]["assets"][0]["path"] = path
        with pytest.raises(ValidationError):
            parse(data)


def test_hash_is_canonical_over_all_settings_and_separate_from_currency_policy():
    rules = load_profile(ROOT / "configs/extract-rules.toml")
    model = load_profile(ROOT / "configs/extract-model.toml")
    expected = hashlib.sha256(
        json.dumps(
            rules.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    assert rules.configuration_sha256 == expected
    assert rules.configuration_sha256 != model.configuration_sha256
    assert rules.profile_id != model.profile_id
    assert rules.currency_policy == model.currency_policy
    reversed_keys = dict(reversed(list(profile_data().items())))
    assert parse(reversed_keys).configuration_sha256 == expected
    for section, key, value in [
        ("limits", "max_pages", 9),
        ("conventions", "date_convention", "dmy"),
        ("routing", "minimum_words", 4),
    ]:
        data = profile_data()
        data[section][key] = value
        assert parse(data).configuration_sha256 != expected
    currency_data = profile_data()
    currency_data["conventions"]["currencies"].pop()
    assert parse(currency_data).currency_policy.policy_sha256 != rules.currency_policy.policy_sha256


def test_declared_ocr_paths_are_private_hashed_and_not_a_readiness_claim():
    data = profile_data()
    data["ocr"].update(
        {
            "state": "declared",
            "runtime_version": "synthetic-test-version",
            "assets": [
                {
                    "name": "english-model",
                    "path": "/private/synthetic/model.bin",
                    "sha256": "a" * 64,
                }
            ],
        }
    )
    profile = parse(data)
    summary = profile.redacted_summary()
    assert "/private/" not in json.dumps(summary)
    assert summary["provider_readiness"] == "unverified"
    assert summary["asset_sha256"]["ocr"] == ["a" * 64]
    data["ocr"]["assets"][0]["path"] = "/private/relocated/model.bin"
    assert parse(data).configuration_sha256 != profile.configuration_sha256
    data["ocr"]["assets"].append(data["ocr"]["assets"][0])
    with pytest.raises(ValidationError):
        parse(data)


def test_loading_and_redacted_inspection_do_not_probe_or_read_provider_assets(monkeypatch):
    real_read = Path.read_text
    reads = []

    def profile_only(path, *args, **kwargs):
        reads.append(path)
        assert path.parent == ROOT / "configs"
        return real_read(path, *args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError("configuration attempted provider IO")

    monkeypatch.setattr(Path, "read_text", profile_only)
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "exists", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    for mode in ["rules", "model"]:
        profile = load_profile(ROOT / "configs" / f"extract-{mode}.toml")
        summary = profile.redacted_summary()
        rendered = json.dumps(summary)
        assert "/Users/" not in rendered
        assert '"path"' not in rendered
        assert summary["provider_readiness"] == "unverified"
        assert summary["configuration_sha256"] == profile.configuration_sha256
        assert summary["ocr"]["state"] == "unprovisioned"
    assert len(reads) == 2


def test_loader_rejects_bad_toml_missing_keys_and_sensitive_errors(tmp_path):
    for content in [
        'password = "DO-NOT-PRINT"',
        "[broken",
        (ROOT / "configs/extract-model.toml")
        .read_text()
        .replace("http://127.0.0.1:11434", "http://secret:DO-NOT-PRINT@127.0.0.1:11434"),
    ]:
        path = tmp_path / "invalid.toml"
        path.write_text(content)
        with pytest.raises(ConfigurationError) as caught:
            load_profile(path)
        assert "DO-NOT-PRINT" not in str(caught.value)
    with pytest.raises(ConfigurationError):
        load_profile(tmp_path / "missing.toml")
