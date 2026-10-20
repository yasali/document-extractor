"""Explicit learner-owned real-provider probe. Never skipped when selected and unavailable."""

import os
from pathlib import Path

import pytest

from extraction_workbench.adapters.ocr import compatibility_probe
from extraction_workbench.config import load_profile

pytestmark = pytest.mark.real_ocr


def test_provisioned_paddle_cpu_text_and_raw_polygons():
    profile_path = os.environ.get("EXTRACT_OCR_PROFILE")
    output = os.environ.get("EXTRACT_OCR_PROBE_OUTPUT")
    assert profile_path and output, "Set the explicit OCR profile and new probe output directory."
    receipt = compatibility_probe(load_profile(Path(profile_path)), Path(output))
    assert receipt["status"] == "passed", (receipt["error_code"], receipt["diagnostic_type"])
    assert receipt["provider_readiness"] is True
    assert receipt["text_check"] and receipt["region_count"] >= 2
    assert receipt["canonical_alignment_verified"] is False
