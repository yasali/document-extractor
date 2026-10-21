"""Explicit learner-run synthetic compatibility measurement, never a default test."""

import os
from pathlib import Path
from typing import cast

import pytest

from extraction_workbench.adapters.ollama import (
    ModelIdentity,
    ProbeSourceRevision,
    compatibility_probe,
    verify_compatibility,
)
from extraction_workbench.config import load_profile
from extraction_workbench.provider_contracts import PromptRevision


@pytest.mark.real_model
def test_provisioned_local_extraction_model():
    profile_path = os.environ.get("EXTRACT_MODEL_PROFILE")
    output = os.environ.get("EXTRACT_MODEL_PROBE_OUTPUT")
    assert profile_path and output, (
        "Set the explicit model profile and a new probe output directory."
    )
    profile = load_profile(Path(profile_path))
    revision = os.environ.get("EXTRACT_MODEL_PROMPT_REVISION", "v1")
    assert revision in {"v1", "offsets-v2", "quotes-v3"}, (
        "Select an explicit supported prompt revision."
    )
    prompt_revision = cast(PromptRevision, revision)
    source = os.environ.get("EXTRACT_MODEL_SOURCE_REVISION", "unlabelled-v1")
    assert source in {"unlabelled-v1", "labelled-table-v2"}, (
        "Select a supported probe source revision."
    )
    source_revision = cast(ProbeSourceRevision, source)
    receipt = compatibility_probe(
        profile, Path(output), prompt_revision=prompt_revision, source_revision=source_revision
    )
    assert receipt["status"] == "passed", receipt["error_code"]
    identity = ModelIdentity.model_validate(receipt["identity"])
    assert (
        verify_compatibility(
            Path(output),
            profile,
            identity,
            prompt_revision=prompt_revision,
            source_revision=source_revision,
        )
        == receipt
    )
