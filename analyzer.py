"""Claude-backed bill parsing, anomaly detection, and letter generation.

Each public function is a single Claude call. Callers should cache.
"""
import json

import anthropic

from prompts import (
    BILL_PARSER_PROMPT,
    LETTER_GENERATOR_PROMPT,
    anomaly_detector_prompt,
)

MODEL = "claude-opus-4-7"
MAX_TOKENS = 4096

_client = anthropic.Anthropic()


def _extract_json(text: str) -> dict:
    """Strip markdown fences if present, then json.loads."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        if text.startswith("json"):
            text = text[4:].lstrip()
    return json.loads(text)


def parse_bill_text(bill_text: str) -> dict:
    """Parse a (possibly redacted) bill text into the structured schema."""
    resp = _client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=BILL_PARSER_PROMPT,
        messages=[{"role": "user", "content": f"Parse this bill:\n\n{bill_text}"}],
    )
    return _extract_json(resp.content[0].text)


def detect_anomalies(bill: dict) -> dict:
    """Audit a parsed bill dict. Returns anomalies with confidence levels."""
    resp = _client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=anomaly_detector_prompt(),
        messages=[
            {
                "role": "user",
                "content": f"Audit this bill:\n\n{json.dumps(bill, indent=2)}",
            }
        ],
    )
    result = _extract_json(resp.content[0].text)
    result.setdefault("anomalies", [])
    result.setdefault("total_estimated_overcharge", 0)
    result.setdefault("potential_recovery", result.get("total_estimated_overcharge", 0))
    result.setdefault("historical_success_rate", 0.4)
    return result


def generate_letter(bill: dict, anomalies: dict) -> str:
    """Draft a dispute letter from HIGH-confidence anomalies only."""
    high = [a for a in anomalies.get("anomalies", []) if a.get("confidence") == "HIGH"]
    if not high:
        return "No high-confidence anomalies were found, so no dispute letter was generated."

    payload = {
        "provider": bill.get("provider", {}),
        "dates": bill.get("dates", {}),
        "account_number_placeholder": bill.get("patient_phi", {}).get("account_number") or "[ACCOUNT NUMBER]",
        "anomalies": high,
    }
    resp = _client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=LETTER_GENERATOR_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Draft the dispute letter:\n\n{json.dumps(payload, indent=2)}",
            }
        ],
    )
    return resp.content[0].text.strip()
