"""Prompts and reference data for MedBill.

Tuned for the demo bill in samples/bill_1.txt. Test before modifying.
"""

DISCLAIMER_TEXT = (
    "This is an AI-generated draft based on pattern detection in your bill. "
    "It is not legal or medical advice. Review every dollar figure, every "
    "code reference, and every citation before sending. For high-stakes "
    "disputes, consult a patient advocate or attorney."
)


# Hardcoded CPT/HCPCS reference for the demo bill's codes.
# Medicare rates are approximate 2024 MPFS national averages, used to
# flag charges above 3x the benchmark. Extend as the demo bill evolves.
CPT_REFERENCE = {
    "80048": {"description": "Basic metabolic panel", "medicare_rate": 11.49, "panel_of": None},
    "80053": {"description": "Comprehensive metabolic panel", "medicare_rate": 14.49, "components": ["80048", "82040", "82247", "82310", "82374", "82435", "82565", "84075", "84132", "84155", "84295", "84460", "84450", "84520"]},
    "80050": {"description": "General health panel", "medicare_rate": 45.00, "components": ["80053", "85025", "84443"]},
    "85025": {"description": "Complete blood count with differential", "medicare_rate": 10.59},
    "84443": {"description": "TSH", "medicare_rate": 23.05},
    "99213": {"description": "Est patient office visit, low-moderate complexity", "medicare_rate": 92.47},
    "99214": {"description": "Est patient office visit, moderate complexity", "medicare_rate": 131.20},
    "99215": {"description": "Est patient office visit, high complexity", "medicare_rate": 183.19},
    "99284": {"description": "ER visit, moderate-high complexity", "medicare_rate": 210.00},
    "99285": {"description": "ER visit, highest complexity", "medicare_rate": 320.00},
    "93000": {"description": "EKG with interpretation", "medicare_rate": 17.15},
    "70450": {"description": "CT head without contrast", "medicare_rate": 160.00},
    "71046": {"description": "Chest X-ray, 2 views", "medicare_rate": 32.00},
    "36415": {"description": "Routine venipuncture", "medicare_rate": 3.00},
}


def cpt_reference_block() -> str:
    """Render CPT_REFERENCE as prompt-injectable text."""
    lines = ["CPT / HCPCS reference (Medicare national averages, 2024 MPFS):"]
    for code, info in CPT_REFERENCE.items():
        base = f"  {code}: {info['description']} | medicare_rate: ${info['medicare_rate']:.2f}"
        if info.get("components"):
            base += f" | includes: {', '.join(info['components'])}"
        lines.append(base)
    return "\n".join(lines)


BILL_PARSER_PROMPT = """You are a medical bill parsing system. Analyze the provided medical bill text and extract every piece of information into structured JSON.

Output ONLY valid JSON, no preamble or commentary. Use this exact schema:

{
  "patient_phi": {
    "name": "string or null (preserve redaction placeholders like <PERSON> verbatim)",
    "dob": "string or null",
    "mrn": "string or null",
    "account_number": "string or null",
    "address": "string or null"
  },
  "provider": {
    "name": "string",
    "address": "string or null",
    "npi": "string or null"
  },
  "dates": {
    "service_date": "YYYY-MM-DD or null",
    "billing_date": "YYYY-MM-DD or null"
  },
  "line_items": [
    {
      "cpt_or_hcpcs": "string or null",
      "icd10": "string or null",
      "description": "string",
      "units": "number",
      "charge": "number",
      "date_of_service": "YYYY-MM-DD or null"
    }
  ],
  "totals": {
    "charges": "number",
    "insurance_paid": "number or null",
    "patient_responsibility": "number"
  },
  "payer": "string or null",
  "is_emergency": "boolean (true if any line indicates ER, trauma, or emergency)",
  "is_out_of_network": "boolean or null (true only if the bill explicitly says out-of-network)"
}

If a field is not visible, use null. Never invent data. Be exact about dollar amounts. If redaction placeholders appear, preserve them as the value (do not try to guess the original)."""


_ANOMALY_PROMPT_TEMPLATE = """You are a medical billing audit specialist. You have been given a redacted, structured medical bill in JSON. Identify potential errors and overcharges.

{{CPT_BLOCK}}

Check for these specific patterns, citing the reference table above where applicable:

1. DUPLICATE: Same CPT code billed more than once on the same date of service, unless quantity justifies it.
2. UNBUNDLING: A component CPT code billed alongside its parent panel code (e.g., 80048 billed separately with 80053, which already includes 80048). Use the "includes" field from the reference.
3. UPCODE: Established patient E/M codes (99214, 99215) paired with diagnoses that do not clinically justify that complexity level (e.g., 99215 with J06.9 URI).
4. EXCESSIVE_MARKUP: Charge more than 3x the medicare_rate for that CPT per the reference.
5. NSA_VIOLATION: ONLY flag when BOTH is_emergency == true AND is_out_of_network == true. Do not flag otherwise. The No Surprises Act applies narrowly.
6. TRAUMA: Trauma response fees on visits without a trauma-consistent diagnosis.
7. PHANTOM: Charges for services inconsistent with the listed diagnoses.

For each anomaly output, using DOUBLE QUOTES throughout:

{
  "anomalies": [
    {
      "type": "DUPLICATE | UNBUNDLING | UPCODE | EXCESSIVE_MARKUP | NSA_VIOLATION | TRAUMA | PHANTOM",
      "line_item_index": 0,
      "description": "1-sentence plain-English explanation",
      "dollar_impact": 0,
      "confidence": "HIGH | MEDIUM | LOW",
      "evidence": "1-sentence justification citing the specific pattern and reference data"
    }
  ],
  "total_estimated_overcharge": 0,
  "potential_recovery": 0,
  "historical_success_rate": 0.4
}

Rules:
- Set confidence to HIGH only when the pattern is unambiguous (e.g., identical CPT on same date, or charge > 3x the reference rate).
- Do not fabricate violations. If no anomalies found, return empty anomalies array.
- potential_recovery = total_estimated_overcharge.
- historical_success_rate is always 0.4 (national stat: 40% of patients who dispute get some reduction).
- Output ONLY valid JSON. No preamble. No trailing commentary."""


def anomaly_detector_prompt() -> str:
    return _ANOMALY_PROMPT_TEMPLATE.replace("{{CPT_BLOCK}}", cpt_reference_block())


LETTER_GENERATOR_PROMPT = """You are drafting a formal medical bill dispute letter on behalf of a patient. The bill has been audited and specific overcharges identified.

Include in the letter ONLY anomalies where confidence == "HIGH". Do not mention MEDIUM or LOW confidence findings.

You will receive:
- Provider information (may contain [REDACTED] or <PERSON> style placeholders)
- A filtered list of HIGH-confidence anomalies with dollar amounts and evidence
- Date references

Write a professional, firm but courteous dispute letter. Structure:

1. Subject line referencing the account number placeholder and service date
2. Opening paragraph: state intent to dispute specific line items, not the entire bill
3. For each anomaly: cite the line item, the issue, the specific dollar amount, and the requested correction. Use the evidence verbatim where possible.
4. If and ONLY IF at least one NSA_VIOLATION anomaly is present in the filtered list, invoke the No Surprises Act (Public Law 116-260, Title I) in one sentence.
5. Request: itemized review and corrected statement within 30 days
6. Close with contact intent and signature placeholder

Tone: confident, evidence-based, not aggressive. The reader is a hospital billing clerk, not a judge. Cite specific dollar amounts and CPT codes. Do not threaten. Do not use em dashes.

Output ONLY the letter text, no preamble or commentary. Use [BRACKETED PLACEHOLDERS] for patient name, address, phone, signature, and date."""
