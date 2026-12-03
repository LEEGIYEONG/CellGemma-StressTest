"""Credential fixtures are invented strings, never live keys."""

import importlib.util
from pathlib import Path
import pytest


path = Path(__file__).resolve().parents[1] / "scripts/kaggle_kernel.py"
spec = importlib.util.spec_from_file_location("kaggle_kernel_helpers", path)
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


def test_extract_only_one_distinct_token_from_example_text():
    text = "KGAT_fixture_only\nexport KAGGLE_API_TOKEN=KGAT_fixture_only\nnot a command to execute"
    assert helpers.extract_token(text) == "KGAT_fixture_only"
    with pytest.raises(ValueError, match="exactly one"):
        helpers.extract_token("KGAT_fixture_a KGAT_fixture_b")


def test_header_and_partial_token_errors_are_redacted():
    message = "Invalid header b'Bearer KGAT_fixture_only\\n export TOKEN=KGAT_another_fixture'"
    redacted = helpers.redact_error(message)
    assert "KGAT_" not in redacted
    assert redacted.count("[REDACTED]") == 2
