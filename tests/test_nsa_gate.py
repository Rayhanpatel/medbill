"""NSA gate (T1.2) — code-side enforcement that NSA only fires when bill is
BOTH emergency AND out-of-network.

This is the trust-but-verify safety net against the model hallucinating
is_out_of_network. Tests all four combinations.
"""
import pytest

from analyzer import _filter_nsa_anomalies


SAMPLE_ANOMALIES = [
    {"type": "NSA_VIOLATION", "dollar_impact": 100, "confidence": "HIGH"},
    {"type": "DUPLICATE", "dollar_impact": 50, "confidence": "HIGH"},
]


@pytest.mark.parametrize("emergency,oon,expected_kept", [
    (True, True, 2),     # both true: NSA legitimate, kept
    (True, False, 1),    # emergency only: NSA dropped
    (False, True, 1),    # OON only: NSA dropped
    (False, False, 1),   # neither: NSA dropped
])
def test_nsa_gate_combinations(emergency, oon, expected_kept):
    bill = {"is_emergency": emergency, "is_out_of_network": oon}
    out = _filter_nsa_anomalies(SAMPLE_ANOMALIES, bill)
    assert len(out) == expected_kept


def test_nsa_gate_handles_missing_fields():
    """A bill dict without is_emergency / is_out_of_network keys at all
    should still drop NSA anomalies (they default to False)."""
    out = _filter_nsa_anomalies(SAMPLE_ANOMALIES, {})
    assert len(out) == 1
    assert out[0]["type"] == "DUPLICATE"


def test_nsa_gate_preserves_other_anomalies():
    """Non-NSA anomalies pass through unchanged regardless of bill flags."""
    anomalies = [
        {"type": "DUPLICATE", "dollar_impact": 100, "confidence": "HIGH"},
        {"type": "UNBUNDLING", "dollar_impact": 200, "confidence": "MEDIUM"},
        {"type": "UPCODE", "dollar_impact": 300, "confidence": "LOW"},
    ]
    out = _filter_nsa_anomalies(anomalies, {})
    assert out == anomalies


def test_nsa_gate_is_pure_does_not_mutate_input():
    """Filter returns a new list; original anomaly list is untouched."""
    bill = {"is_emergency": False, "is_out_of_network": False}
    anomalies = list(SAMPLE_ANOMALIES)
    original_len = len(anomalies)
    _filter_nsa_anomalies(anomalies, bill)
    assert len(anomalies) == original_len
