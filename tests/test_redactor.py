"""Redactor unit tests. No network, no API. All offline.

Covers:
  - True positives (real PHI gets redacted)
  - False-positive guards (English text after a PHI label is preserved)
  - Word boundary (PHI ID followed by English: only ID redacted)
  - CPT preservation (medical codes survive the regex pre-pass)
"""
import pytest

from redactor import _pre_pass


TRUE_POSITIVES = [
    ("Account Number: A-29384756", "<ACCOUNT_REDACTED>"),
    ("MRN: 00-4521-887", "<MRN_REDACTED>"),
    ("Medical Record No 4729103", "<MRN_REDACTED>"),
    ("Patient ID: P-12345", "<PATIENT_ID_REDACTED>"),
    ("Date of Birth: 1980-01-14", "<DOB_REDACTED>"),
    ("DOB: 01/14/1980", "<DOB_REDACTED>"),
    ("Policy Number: BCMD-4729103", "<INSURANCE_ID_REDACTED>"),
    ("Group #: GRP-99812", "<INSURANCE_ID_REDACTED>"),
    ("Member ID: MBR-44871", "<INSURANCE_ID_REDACTED>"),
    ("Subscriber #: SUB-17234", "<INSURANCE_ID_REDACTED>"),
    ("SSN: 123-45-6789", "<SSN_REDACTED>"),
]


@pytest.mark.parametrize("text,marker", TRUE_POSITIVES)
def test_redacts_real_phi(text, marker):
    out = _pre_pass(text)
    assert marker in out, f"{text!r} -> {out!r}, expected {marker}"


# Words that come after a PHI label but are clearly English, not PHI.
FALSE_POSITIVE_GUARDS = [
    "Account info will be provided",
    "Account No 5 of 10 visits",
    "Member benefits explained on page",
    "Group meeting scheduled today",
    "Subscriber privileges include",
    "Patient ID information provided to staff",
    "MRN questions can be addressed",
]


@pytest.mark.parametrize("text", FALSE_POSITIVE_GUARDS)
def test_does_not_redact_english(text):
    out = _pre_pass(text)
    assert "REDACTED" not in out, f"false positive: {text!r} -> {out!r}"


def test_word_boundary_preserves_surrounding_text():
    """PHI ID followed by English: only the ID should be redacted."""
    text = "MRN: 00-4521-887 patient stable for discharge"
    out = _pre_pass(text)
    assert "<MRN_REDACTED>" in out
    assert "patient stable for discharge" in out, \
        f"surrounding English lost: {out!r}"


# CPT codes the analyzer references — all 5 digits, must survive redaction
CPT_CODES_TO_PRESERVE = [
    "80048", "80053", "80050", "85025", "84443",
    "99213", "99214", "99215", "99284", "99285",
    "93000", "70450", "71046", "36415",
]


def test_preserves_cpt_codes():
    """A line item charge with a 5-digit CPT must survive _pre_pass."""
    text = " ".join(f"Service {code} $500" for code in CPT_CODES_TO_PRESERVE)
    out = _pre_pass(text)
    for code in CPT_CODES_TO_PRESERVE:
        assert code in out, f"CPT {code} dropped: {out!r}"


def test_redact_returns_method_label():
    """Public redact() returns (text, method_str). Method is human-readable."""
    from redactor import redact
    out, method = redact("MRN: 00-4521-887 J06.9 acute URI")
    assert "REDACTED" in out
    assert "00-4521-887" not in out
    assert "on-device" in method
