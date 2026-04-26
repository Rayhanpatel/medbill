"""Claude-backed bill parsing, anomaly detection, and letter generation.

Parse and detect use Anthropic tool-use so the SDK enforces schema; we get
a typed dict directly off the tool block. Letter generation stays freeform
text. The long anomaly system prompt (with the CPT reference block) is
marked cacheable; second-and-later calls within the 5-minute window pay
~10% of the cached input cost.
"""
import json
import time

import anthropic

from prompts import (
    BILL_PARSER_PROMPT,
    LETTER_GENERATOR_PROMPT,
    anomaly_detector_prompt,
)

MODEL = "claude-opus-4-7"
MAX_TOKENS = 4096

_client_singleton: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    """Lazy client so importing this module never requires ANTHROPIC_API_KEY."""
    global _client_singleton
    if _client_singleton is None:
        _client_singleton = anthropic.Anthropic()
    return _client_singleton


# ----- Tool schemas -----

_BILL_PARSE_TOOL = {
    "name": "submit_parsed_bill",
    "description": "Submit the structured representation of the medical bill.",
    "input_schema": {
        "type": "object",
        "properties": {
            "patient_phi": {
                "type": "object",
                "description": "Preserve redaction placeholders like <PERSON> verbatim.",
                "properties": {
                    "name": {"type": ["string", "null"]},
                    "dob": {"type": ["string", "null"]},
                    "mrn": {"type": ["string", "null"]},
                    "account_number": {"type": ["string", "null"]},
                    "address": {"type": ["string", "null"]},
                },
            },
            "provider": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "address": {"type": ["string", "null"]},
                    "npi": {"type": ["string", "null"]},
                },
                "required": ["name"],
            },
            "dates": {
                "type": "object",
                "properties": {
                    "service_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
                    "billing_date": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
                },
            },
            "line_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "cpt_or_hcpcs": {"type": ["string", "null"]},
                        "icd10": {"type": ["string", "null"]},
                        "description": {"type": "string"},
                        "units": {"type": "number"},
                        "charge": {"type": "number"},
                        "date_of_service": {"type": ["string", "null"]},
                    },
                    "required": ["description", "units", "charge"],
                },
            },
            "totals": {
                "type": "object",
                "properties": {
                    "charges": {"type": "number"},
                    "insurance_paid": {"type": ["number", "null"]},
                    "patient_responsibility": {"type": "number"},
                },
                "required": ["charges", "patient_responsibility"],
            },
            "payer": {"type": ["string", "null"]},
            "is_emergency": {
                "type": "boolean",
                "description": "True if any line indicates ER, trauma, or emergency.",
            },
            "is_out_of_network": {
                "type": ["boolean", "null"],
                "description": "True only if the bill explicitly says out-of-network.",
            },
        },
        "required": ["provider", "line_items", "totals", "is_emergency"],
    },
}


_ANOMALY_TYPES = [
    "DUPLICATE", "UNBUNDLING", "UPCODE",
    "EXCESSIVE_MARKUP", "NSA_VIOLATION", "TRAUMA", "PHANTOM",
]


_AUDIT_TOOL = {
    "name": "submit_audit_report",
    "description": "Submit anomalies and overcharges identified in the audit.",
    "input_schema": {
        "type": "object",
        "properties": {
            "anomalies": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "enum": _ANOMALY_TYPES},
                        "line_item_index": {"type": "integer", "minimum": 0},
                        "description": {"type": "string"},
                        "dollar_impact": {"type": "number"},
                        "confidence": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
                        "evidence": {"type": "string"},
                    },
                    "required": ["type", "line_item_index", "description",
                                 "dollar_impact", "confidence", "evidence"],
                },
            },
        },
        "required": ["anomalies"],
    },
}


# ----- Transport helpers -----

def _call_claude_tool(system_text: str, user: str, tool: dict, tool_name: str,
                      max_tokens: int = MAX_TOKENS) -> tuple[dict, dict]:
    """Force Claude to call a specific tool. Returns (tool_input, usage_dict).

    The system prompt block is marked cacheable. Anthropic silently skips
    caching for prompts under the 1024-token threshold; the long anomaly
    system prompt is over the threshold so this matters there.
    """
    client = _get_client()
    for attempt in range(2):
        try:
            resp = client.messages.create(
                model=MODEL,
                max_tokens=max_tokens,
                system=[{
                    "type": "text",
                    "text": system_text,
                    "cache_control": {"type": "ephemeral"},
                }],
                tools=[tool],
                tool_choice={"type": "tool", "name": tool_name},
                messages=[{"role": "user", "content": user}],
            )
            for block in resp.content:
                if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                    usage = {
                        "input_tokens": resp.usage.input_tokens,
                        "output_tokens": resp.usage.output_tokens,
                        "cache_read_input_tokens":
                            getattr(resp.usage, "cache_read_input_tokens", 0) or 0,
                        "cache_creation_input_tokens":
                            getattr(resp.usage, "cache_creation_input_tokens", 0) or 0,
                    }
                    return dict(block.input), usage
            raise RuntimeError(f"Model did not call {tool_name}")
        except anthropic.RateLimitError:
            if attempt == 0:
                time.sleep(2)
                continue
            raise
    raise RuntimeError("unreachable")


def _call_claude_text(system_text: str, user: str,
                      max_tokens: int = MAX_TOKENS) -> str:
    """Plain text response. Used by generate_letter."""
    client = _get_client()
    for attempt in range(2):
        try:
            resp = client.messages.create(
                model=MODEL,
                max_tokens=max_tokens,
                system=[{
                    "type": "text",
                    "text": system_text,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[{"role": "user", "content": user}],
            )
            return resp.content[0].text
        except anthropic.RateLimitError:
            if attempt == 0:
                time.sleep(2)
                continue
            raise
    raise RuntimeError("unreachable")


# ----- Domain logic -----

def _filter_nsa_anomalies(anomalies: list, bill: dict) -> list:
    """Drop NSA_VIOLATION anomalies unless the bill is BOTH emergency AND
    out-of-network. The prompt enforces this rule too; this is the trust-
    but-verify safety net for is_out_of_network hallucinations.
    """
    is_emergency = bool(bill.get("is_emergency"))
    is_oon = bool(bill.get("is_out_of_network"))
    if is_emergency and is_oon:
        return anomalies
    return [a for a in anomalies if a.get("type") != "NSA_VIOLATION"]


def parse_bill_text(bill_text: str) -> dict:
    """Parse a (possibly redacted) bill text into the structured schema."""
    bill, _usage = _call_claude_tool(
        system_text=BILL_PARSER_PROMPT,
        user=f"Parse this bill and call submit_parsed_bill with the result:\n\n{bill_text}",
        tool=_BILL_PARSE_TOOL,
        tool_name="submit_parsed_bill",
    )
    return bill


def detect_anomalies(bill: dict) -> dict:
    """Audit a parsed bill dict. Returns anomalies with confidence levels."""
    result, _usage = _call_claude_tool(
        system_text=anomaly_detector_prompt(),
        user=("Audit this bill and call submit_audit_report with the findings:\n\n"
              + json.dumps(bill, indent=2)),
        tool=_AUDIT_TOOL,
        tool_name="submit_audit_report",
    )
    result.setdefault("anomalies", [])
    # Code-side NSA gate: trust-but-verify against model hallucination.
    result["anomalies"] = _filter_nsa_anomalies(result["anomalies"], bill)
    # Recompute total after filtering so dropped anomalies don't inflate it.
    total = sum(float(a.get("dollar_impact") or 0) for a in result["anomalies"])
    result["total_estimated_overcharge"] = total
    result["potential_recovery"] = total
    result["historical_success_rate"] = 0.4
    return result


def generate_letter(bill: dict, anomalies: dict) -> str:
    """Draft a dispute letter from HIGH-confidence anomalies only."""
    high = [a for a in anomalies.get("anomalies", []) if a.get("confidence") == "HIGH"]
    if not high:
        return "No high-confidence anomalies were found, so no dispute letter was generated."

    payload = {
        "provider": bill.get("provider", {}),
        "dates": bill.get("dates", {}),
        "account_number_placeholder":
            bill.get("patient_phi", {}).get("account_number") or "[ACCOUNT NUMBER]",
        "anomalies": high,
    }
    text = _call_claude_text(
        system_text=LETTER_GENERATOR_PROMPT,
        user=f"Draft the dispute letter:\n\n{json.dumps(payload, indent=2)}",
    )
    return text.strip()


# ----- Internal helpers exposed for tests / introspection -----

def _last_usage() -> dict | None:
    """For pytest visibility into token usage. Updated by detect_anomalies."""
    return _LAST_USAGE.get("anomaly_detector")


_LAST_USAGE: dict[str, dict] = {}


def _detect_anomalies_with_usage(bill: dict) -> tuple[dict, dict]:
    """Same as detect_anomalies but also returns token usage for cache verification."""
    result, usage = _call_claude_tool(
        system_text=anomaly_detector_prompt(),
        user=("Audit this bill and call submit_audit_report with the findings:\n\n"
              + json.dumps(bill, indent=2)),
        tool=_AUDIT_TOOL,
        tool_name="submit_audit_report",
    )
    result.setdefault("anomalies", [])
    result["anomalies"] = _filter_nsa_anomalies(result["anomalies"], bill)
    total = sum(float(a.get("dollar_impact") or 0) for a in result["anomalies"])
    result["total_estimated_overcharge"] = total
    result["potential_recovery"] = total
    result["historical_success_rate"] = 0.4
    _LAST_USAGE["anomaly_detector"] = usage
    return result, usage
