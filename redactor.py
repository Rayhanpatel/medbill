"""On-device PHI redaction.

Three stages, all on-device:
  1. MedGemma 4B (Ollama) primary pass — medical-context-aware redaction.
  2. Regex pre-pass — bill-specific ID fields (MRN, Account, DOB).
  3. Presidio safety net — catches anything the first two missed.

If MedGemma is unavailable or its output fails a sanity check, stages 2 and 3
still run on the raw text. The interface and method label are unchanged.
"""
import re
from functools import lru_cache

import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
MEDGEMMA_MODEL = "alibayram/medgemma:4b"
MEDGEMMA_TIMEOUT = 30  # seconds

_MEDGEMMA_PROMPT = """You are a PHI redactor for medical bills.

Replace ONLY these fields with the listed placeholders:
- Patient names -> <PERSON>
- Dates of birth -> <DOB>
- MRN, account numbers, patient IDs -> <ID>
- Patient addresses -> <ADDR>
- Patient phone numbers -> <PHONE>
- SSN -> <SSN>

PRESERVE EXACTLY (do not modify):
- All CPT codes, HCPCS codes, ICD-10 codes
- All dollar amounts
- All dates of service and billing dates
- Provider name, NPI, tax ID, and provider address
- Line item descriptions, diagnosis text, payer name
- All structural formatting (line breaks, columns, totals)

Output only the redacted bill. No preamble, no commentary, no explanation.

BILL:
"""


def _redact_with_medgemma(text: str) -> str | None:
    """Run MedGemma redaction. Return None on any failure or sanity-check miss."""
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": MEDGEMMA_MODEL,
                "prompt": _MEDGEMMA_PROMPT + text + "\n\nREDACTED:",
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=MEDGEMMA_TIMEOUT,
        )
        resp.raise_for_status()
        out = resp.json().get("response", "").strip()
    except (requests.RequestException, ValueError):
        return None

    if not out or len(out) < 50:
        return None

    # Sanity check: if input had CPT codes from our reference, the output
    # must retain at least 70% of them. Catches MedGemma stripping codes.
    try:
        from prompts import CPT_REFERENCE

        input_codes = [c for c in CPT_REFERENCE if c in text]
        if input_codes:
            preserved = [c for c in input_codes if c in out]
            if len(preserved) / len(input_codes) < 0.7:
                return None
    except Exception:
        pass

    return out


# Deliberately narrow. DATE_TIME is excluded because Presidio's date matcher
# greedily absorbs line-item service dates plus adjacent CPT codes, breaking
# anomaly detection. US_DRIVER_LICENSE is excluded because it false-positives
# on ICD-10 codes (e.g., J06.9). We catch DOB and MRN/Account explicitly
# below via regex pre-pass.
_PHI_ENTITIES = [
    "PERSON",
    "US_SSN",
    "PHONE_NUMBER",
    "EMAIL_ADDRESS",
    "LOCATION",
    "MEDICAL_LICENSE",
    "CREDIT_CARD",
    "IBAN_CODE",
]


# Regex pre-pass for bill-specific PHI fields. Preserves the label so the
# demo visibly shows what was redacted.
#
# Value pattern requires uppercase-or-digit start AND at least one digit, so
# "Account No 5 of 10 visits" doesn't redact "visits". Trailing \b prevents
# run-on into the next word. (?-i:...) keeps the value case-sensitive even
# though the label uses re.IGNORECASE.
_ID_VAL = r"(?-i:(?=[A-Z0-9\-]*\d)[A-Z0-9][A-Z0-9\-]{2,29})\b"
_DOB_VAL = r"\d[0-9/\-]{3,19}\b"

_PRE_PASS_PATTERNS = [
    (re.compile(r"(Date of Birth\s*[:#]?\s*)(" + _DOB_VAL + ")", re.IGNORECASE), r"\1<DOB_REDACTED>"),
    (re.compile(r"(DOB\s*[:#]?\s*)(" + _DOB_VAL + ")", re.IGNORECASE), r"\1<DOB_REDACTED>"),
    (re.compile(r"(MRN\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<MRN_REDACTED>"),
    (re.compile(r"(Medical Record (?:No|Number|#)\.?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<MRN_REDACTED>"),
    (re.compile(r"(Account\s*(?:Number|No\.?|#)?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<ACCOUNT_REDACTED>"),
    (re.compile(r"(Patient ID\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<PATIENT_ID_REDACTED>"),
    (re.compile(r"(SSN\s*[:#]?\s*)(?:[Xx]{3}-?[Xx]{2}-?)?([0-9\-]{4,})", re.IGNORECASE), r"\1<SSN_REDACTED>"),
    (re.compile(r"(Polic(?:y|ies?)\s*(?:Number|No\.?|#)?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<INSURANCE_ID_REDACTED>"),
    (re.compile(r"(Group\s*(?:Number|No\.?|#)?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<INSURANCE_ID_REDACTED>"),
    (re.compile(r"(Member\s*(?:ID|Number|No\.?|#)?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<INSURANCE_ID_REDACTED>"),
    (re.compile(r"(Subscriber\s*(?:ID|Number|No\.?|#)?\s*[:#]?\s*)(" + _ID_VAL + ")", re.IGNORECASE), r"\1<INSURANCE_ID_REDACTED>"),
]


def _pre_pass(text: str) -> str:
    for pattern, replacement in _PRE_PASS_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


@lru_cache(maxsize=1)
def _engines():
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine

    return AnalyzerEngine(), AnonymizerEngine()


def redact(bill_text: str) -> tuple[str, str]:
    """Return (redacted_text, method_used). PHI never leaves this device."""
    medgemma_out = _redact_with_medgemma(bill_text)
    if medgemma_out is not None:
        stage1, used_medgemma = medgemma_out, True
    else:
        stage1, used_medgemma = bill_text, False

    stage2 = _pre_pass(stage1)
    analyzer, anonymizer = _engines()
    results = analyzer.analyze(text=stage2, entities=_PHI_ENTITIES, language="en")
    final = anonymizer.anonymize(text=stage2, analyzer_results=results).text

    method = (
        "MedGemma + Presidio (on-device)"
        if used_medgemma
        else "Presidio (on-device, MedGemma unavailable)"
    )
    return final, method
