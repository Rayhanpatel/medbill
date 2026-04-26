"""Analyzer unit tests for behavior that doesn't need the API."""
import os

import pytest


def test_imports_without_api_key(monkeypatch):
    """Importing analyzer must not require ANTHROPIC_API_KEY at import time.
    Module-load eager-init is the bug T1.1 fixed."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # Reload to force re-import
    import importlib

    import analyzer
    importlib.reload(analyzer)
    # Touching the lazy getter without env var should also be clean until
    # we actually try to use it
    assert callable(analyzer._get_client)


def test_tool_schemas_well_formed():
    """Both tool schemas have the required Anthropic fields."""
    import analyzer
    for tool in (analyzer._BILL_PARSE_TOOL, analyzer._AUDIT_TOOL):
        assert "name" in tool
        assert "description" in tool
        assert "input_schema" in tool
        assert tool["input_schema"]["type"] == "object"
        assert "properties" in tool["input_schema"]


def test_anomaly_tool_enumerates_all_types():
    """The audit tool's enum must match the seven anomaly categories the
    prompts and downstream code expect."""
    import analyzer
    expected = {"DUPLICATE", "UNBUNDLING", "UPCODE", "EXCESSIVE_MARKUP",
                "NSA_VIOLATION", "TRAUMA", "PHANTOM"}
    actual = set(analyzer._AUDIT_TOOL["input_schema"]["properties"]
                 ["anomalies"]["items"]["properties"]["type"]["enum"])
    assert actual == expected
