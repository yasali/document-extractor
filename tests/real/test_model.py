"""Explicit learner-run synthetic compatibility measurement, never a default test."""

import os
from pathlib import Path

import pytest

from extraction_workbench.adapters.ollama import (
    ModelIdentity,
    compatibility_probe,
    verify_compatibility,
)
from extraction_workbench.config import load_profile


@pytest.mark.real_model
def test_provisioned_local_extraction_model():
    profile_path = os.environ.get("EXTRACT_MODEL_PROFILE")
    output = os.environ.get("EXTRACT_MODEL_PROBE_OUTPUT")
    assert profile_path and output, (
        "Set the explicit model profile and a new probe output directory."
    )
    profile = load_profile(Path(profile_path))
    receipt = compatibility_probe(profile, Path(output))
    assert receipt["status"] == "passed", receipt["error_code"]
    identity = ModelIdentity.model_validate(receipt["identity"])
    assert verify_compatibility(Path(output), profile, identity) == receipt
