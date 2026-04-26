"""End-to-end pipeline smoke test. Hits Anthropic API, ~$0.40 per run.

Marked `@pytest.mark.slow` so it only runs with `pytest --run-slow`.
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SAMPLE_BILL = ROOT / "samples" / "bill_1.txt"


@pytest.mark.slow
def test_pipeline_end_to_end():
    """Full pipeline on the synthetic fixture must:
    - Redact PHI (no leaks of John, account number, MRN)
    - Parse with tool-use producing valid Bill structure
    - Detect >= 2 HIGH-confidence anomalies
    - Generate a substantive dispute letter
    - Invoke NSA correctly (bill_1 is ER + OON, so NSA is legitimate)
    """
    from analyzer import detect_anomalies, generate_letter, parse_bill_text
    from redactor import redact

    bill_text = SAMPLE_BILL.read_text()
    redacted, method = redact(bill_text)

    # PHI guards
    assert "John" not in redacted, "PHI leak: name in redacted output"
    assert "A-29384756" not in redacted, "PHI leak: account number"
    assert "00-4521-887" not in redacted, "PHI leak: MRN"
    assert "on-device" in method

    # Parse via tool-use
    bill = parse_bill_text(redacted)
    assert bill["provider"]["name"], "provider name missing"
    assert len(bill["line_items"]) >= 5, f"too few line items: {bill['line_items']}"
    assert bill["is_emergency"] is True, "ER status should be detected"

    # Detect anomalies
    report = detect_anomalies(bill)
    assert "anomalies" in report
    high = [a for a in report["anomalies"] if a["confidence"] == "HIGH"]
    assert len(high) >= 2, f"expected >= 2 HIGH anomalies, got {len(high)}"
    assert report["total_estimated_overcharge"] > 0
    # potential_recovery == total_estimated_overcharge per T1 contract
    assert report["potential_recovery"] == report["total_estimated_overcharge"]
    assert report["historical_success_rate"] == 0.4

    # Letter
    letter = generate_letter(bill, report)
    assert len(letter) > 200, f"letter too short: {len(letter)} chars"

    # NSA in letter only if NSA in HIGH list (T1.2 invariant tested live)
    nsa_in_high = any(a["type"] == "NSA_VIOLATION" for a in high)
    if nsa_in_high:
        assert "No Surprises Act" in letter or "116-260" in letter, \
            "NSA flagged but letter doesn't invoke NSA"
