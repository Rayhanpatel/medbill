"""Shared pytest configuration.

`--run-slow` enables tests that hit the Anthropic API. Without the flag, the
suite runs offline (no network, no cost).
"""
import os
import sys

import pytest

# Make the project root importable so tests can `from analyzer import ...`
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def pytest_addoption(parser):
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="Run tests that hit the Anthropic API (~$0.40 each).",
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "slow: hits the Anthropic API; only runs with --run-slow",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-slow"):
        return
    skip_slow = pytest.mark.skip(reason="needs --run-slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip_slow)
