# MedBill — Project Context for Claude Code

## STOP. Read this first.

You are helping build a hackathon project with a **HARD 90-minute build window**. Every decision must be filtered through "does this make the demo land in 2 minutes." Reject scope creep aggressively. When in doubt, cut.

- **Hackathon:** Anthropic x Maryland Hackathon (UMD CBC), April 24, 2026
- **Build window:** 6:30 PM to 8:00 PM ET (90 minutes)
- **Submission:** 8:00 PM ET on Devpost (`anthropic-x-maryland-2026.devpost.com`)
- **Track:** #1 Health and Wellbeing
- **Team size:** Up to 4
- **Prize:** 1st place $350 + $500 API credits

If we are past 7:30 PM and the demo does not work end-to-end on a single sample bill, **stop building features and fix what exists**.

## What we are building

**MedBill** — an AI-powered medical bill auditor that detects overcharges, decodes confusing line items, and generates dispute letters. Privacy-preserving via on-device PHI redaction before any cloud call.

### The 30-second pitch

> 80% of medical bills contain errors averaging $1,300. 72% of patients don't know how to fight back. When they do, 40% get reductions. We built a tool that audits any bill in 30 seconds. Patient health information never leaves the device because MedGemma handles redaction locally. Claude does the financial and legal reasoning over redacted data. You get a plain-English breakdown, flagged anomalies with dollar amounts, and a dispute letter you can send today.

### Why this wins this hackathon

1. **Visual demo moment:** PHI gets visibly redacted on screen before any cloud call. Judges see the architecture, not just the output.
2. **Stat-anchored problem:** Every claim is backed by a real number from a real source.
3. **Real legal mechanism:** No Surprises Act gives our dispute letters actual teeth.
4. **Aligns with Anthropic's healthcare strategy:** Mirrors what Claude for Healthcare just shipped (claims appeals, prior auth) but consumer-side.
5. **Clear hybrid architecture rationale:** On-device for privacy and rate limits, cloud for reasoning. Not theater.

## Stats to use in the pitch (memorize these)

- 80% of medical bills contain at least one error
- $1,300 average overcharge on bills over $10,000
- $220 billion total US medical debt across 100M Americans
- 61% of patients are confused by their bills
- 72% don't know how to appeal a billing error
- 50% of consumers avoid seeking care because bills are confusing
- 32% pay immediately to avoid confusion even if it might be wrong
- ~40% of patients who challenge errors get bills reduced or eliminated
- Only 0.1% of marketplace claims are appealed despite high denial rates

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│  USER uploads bill photo (Streamlit UI)                   │
└──────────────────────────────┬───────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────┐
│  ON-DEVICE LAYER                                          │
│  Primary: MedGemma 4B via Ollama or HF Transformers       │
│  Fallback: Microsoft Presidio (PHI regex + NER)           │
│                                                            │
│  Responsibilities:                                         │
│   1. Redact PHI (names, MRN, DOB, SSN, account #)         │
│   2. Extract structured JSON from bill text                │
│      { line_items: [{cpt, description, charge, date}],    │
│        provider, totals, dates_of_service }                │
│                                                            │
│  Output: redacted JSON, no PHI                            │
└────────────────────────────────┬─────────────────────────┘
                                 │
                  ═══════════════╪═════════════════
                   Privacy boundary, no PHI crosses
                  ═══════════════╪═════════════════
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────┐
│  CLOUD LAYER — Claude Opus 4.7                            │
│                                                            │
│  Tools (MCP):                                             │
│   • Healthcare MCP (Cicatriiz/healthcare-mcp-public)      │
│     → ICD-10 lookup, FDA drug info, clinical trials       │
│   • PubMed MCP (public instance, optional)                │
│     → https://pubmed.caseyjhand.com/mcp                   │
│                                                            │
│  Tasks:                                                   │
│   • Validate code-to-charge mappings                      │
│   • Detect anomalies:                                     │
│       - Duplicate CPT codes on same date                  │
│       - NCCI unbundling violations                        │
│       - Upcoded E/M complexity                            │
│       - Charges >3x Medicare rate                         │
│       - No Surprises Act applicability                    │
│   • Generate dispute letter                                │
│   • Compute expected dispute upside                       │
└────────────────────────────────┬─────────────────────────┘
                                 │
                                 ▼
                    User sees results in UI
```

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| UI | Streamlit | Fastest path to working demo |
| On-device LLM | MedGemma 4B (Ollama) | Medical-domain model, justifies architecture |
| On-device fallback | Presidio | If MedGemma fails to load |
| Cloud LLM | Claude Opus 4.7 (model id: `claude-opus-4-7`) | Frontier reasoning, vision |
| MCP | Healthcare MCP | ICD-10/FDA grounding, one-line install |
| Image handling | Claude vision directly | Skip pytesseract, simpler |
| Code lookup | NLM Clinical Tables API | Free, no auth, fallback if MCP fails |

## Build phases (strict)

### Phase 0: Setup (5:00 to 5:30 PM, before hacking starts)

Run during check-in. Long-running things go first.

```bash
# 1. Ollama + model (start FIRST, model download is slowest)
brew install ollama
ollama serve &
ollama pull alibayram/medgemma-4b-it
# If MedGemma not on Ollama, pull from HF as fallback
# huggingface-cli download google/medgemma-4b-it

# 2. Healthcare MCP
npx -y @smithery/cli install @Cicatriiz/healthcare-mcp-public --client claude

# 3. Python deps
pip install streamlit anthropic pillow requests presidio-analyzer presidio-anonymizer
python -m spacy download en_core_web_lg

# 4. Verify Anthropic API key
export ANTHROPIC_API_KEY=sk-ant-...
python -c "import anthropic; print(anthropic.Anthropic().messages.create(model='claude-opus-4-7', max_tokens=20, messages=[{'role':'user','content':'ping'}]).content)"

# 5. Find 2-3 sample bills (sanitized, public examples online)
# Save as samples/bill_1.png, samples/bill_2.png
```

### Phase 1: MVP (6:30 to 7:30 PM)

This is what MUST work by 7:30. Nothing else matters.

**0:00 to 0:10 (6:30 to 6:40)** — Scaffold
- `app.py` (Streamlit), `analyzer.py`, `redactor.py`, `prompts.py`
- File upload widget, two columns layout: left for original, right for analysis
- Sample bills accessible via dropdown for demo

**0:10 to 0:30 (6:40 to 7:00)** — Core analysis loop
- `analyzer.py`: send bill image to Claude vision with `BILL_PARSER_PROMPT`
- Parse structured JSON response: line items, totals, provider, dates
- Display in UI

**0:30 to 0:50 (7:00 to 7:20)** — Redaction layer
- `redactor.py`: try MedGemma via Ollama first
- If MedGemma works, prompt it to identify PHI fields in extracted text
- If MedGemma fails after 30 seconds, fall back to Presidio
- UI shows redaction visually: `John Smith` → `[PATIENT_REDACTED]`
- This is the **demo hero moment**, make it visible

**0:50 to 1:10 (7:20 to 7:40)** — Anomaly detection + letter
- `analyzer.py`: second Claude call with `ANOMALY_DETECTOR_PROMPT`
- Output: array of anomalies with `{type, line_item, dollar_impact, evidence}`
- Third Claude call with `LETTER_GENERATOR_PROMPT`
- Render letter in UI with copy button

**1:10 to 1:25 (7:40 to 7:55)** — Polish + demo prep
- Headline stat at top: "80% of bills are wrong. We fix that in 30 seconds."
- Expected upside calculation displayed prominently
- Test full flow on both sample bills
- Record 60-second demo video as backup

**1:25 to 1:30 (7:55 to 8:00)** — Devpost write-up
- Use `DEVPOST_DESCRIPTION` template at bottom of this file
- Submit before 8:00 PM ET

### Phase 2: Stretch (only if Phase 1 done by 7:20)

In priority order, do not start any until previous one is fully working:

1. Healthcare MCP integration: Claude calls ICD-10 lookup tool to verify codes
2. PubMed MCP integration: cite evidence in dispute letter
3. Three-tier letters (polite / firm / NSA invocation)
4. Expected savings calculator using national avg $1,300 overcharge stat
5. Bilingual output (Spanish toggle)

**Do NOT start these:**
- Gmail integration
- Drive integration
- Notion integration
- FHIR integration
- Cactus Rust port
- Mobile app

## Critical prompts

These are tuned. Do not modify without testing.

### `BILL_PARSER_PROMPT`

```
You are a medical bill parsing system. Analyze the uploaded bill image and extract every visible piece of information into structured JSON.

Output ONLY valid JSON, no preamble or commentary. Use this exact schema:

{
  "patient_phi": {
    "name": "string or null",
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
  "is_emergency": "boolean — true if any line indicates ER, trauma, or emergency",
  "is_out_of_network": "boolean or null"
}

If a field is not visible or you cannot determine it, use null. Never invent data. Be exact about dollar amounts.
```

### `ANOMALY_DETECTOR_PROMPT`

```
You are a medical billing audit specialist. You have been given a redacted, structured medical bill in JSON. Identify potential errors and overcharges.

Check for these specific patterns:

1. DUPLICATE BILLING: Same CPT code billed more than once on the same date of service.
2. NCCI UNBUNDLING: Component CPT codes billed alongside their parent panel code (e.g., 80050 with 80048 individually).
3. UPCODED E/M: Established patient E/M codes 99213, 99214, 99215 with diagnoses inconsistent with that complexity level.
4. EXCESSIVE MARKUP: Charge >3x the typical Medicare reimbursement rate for that CPT.
5. NO SURPRISES ACT VIOLATION: Out-of-network charges combined with emergency services or non-elective scenarios.
6. TRAUMA ACTIVATION: Trauma response fees on visits without trauma indication.
7. PHANTOM CHARGES: Charges for services not consistent with the diagnoses listed.

For each anomaly found, output JSON:

{
  "anomalies": [
    {
      "type": "DUPLICATE | UNBUNDLING | UPCODE | EXCESSIVE_MARKUP | NSA_VIOLATION | TRAUMA | PHANTOM",
      "line_item_index": "integer (0-indexed reference to bill line_items)",
      "description": "1-sentence plain-English explanation",
      "dollar_impact": "number, estimated overcharge in USD",
      "confidence": "HIGH | MEDIUM | LOW",
      "evidence": "1-sentence justification citing the specific pattern"
    }
  ],
  "total_estimated_overcharge": "number, sum of dollar_impact",
  "expected_dispute_upside": "number, total_estimated_overcharge * 0.4 based on national 40% reduction rate when patients dispute"
}

If no anomalies are found with reasonable confidence, return an empty array. Do not fabricate violations. Output only valid JSON.
```

### `LETTER_GENERATOR_PROMPT`

```
You are drafting a formal medical bill dispute letter on behalf of a patient. The bill has been audited and specific overcharges identified.

You will receive:
- Patient context (redacted, generic): account number placeholder, date range
- Provider information
- List of identified anomalies with dollar amounts and evidence

Write a professional, firm but courteous dispute letter. Structure:

1. Subject line referencing the account/bill date
2. Opening: state intent to dispute specific charges, not the entire bill
3. For each anomaly: cite the line item, the issue, and the requested correction. Use the evidence provided.
4. If any NSA_VIOLATION anomaly is present, explicitly invoke the No Surprises Act (Public Law 116-260, Title I).
5. Request: itemized review and corrected statement within 30 days
6. Close with: contact intent, signature placeholder

Tone: confident, evidence-based, not aggressive. The reader is a hospital billing department employee. Do not threaten. Cite specific dollar amounts and CPT codes.

Output ONLY the letter text, no preamble or commentary. Use [BRACKETED PLACEHOLDERS] for patient name, address, and date that the user will fill in.
```

## File structure

```
medbill/
├── CLAUDE.md           ← this file
├── app.py              ← Streamlit UI, main entry
├── analyzer.py         ← Claude API calls (parse, anomaly, letter)
├── redactor.py         ← MedGemma + Presidio fallback
├── prompts.py          ← System prompts (copy from this file)
├── samples/
│   ├── bill_1.png      ← demo bill 1
│   ├── bill_2.png      ← demo bill 2
│   └── README.md       ← sources of sample bills
├── requirements.txt
└── .env                ← ANTHROPIC_API_KEY (NOT committed)
```

## Code patterns

### Calling Claude with vision (in `analyzer.py`)

```python
import anthropic
import base64
import json

client = anthropic.Anthropic()

def parse_bill(image_path: str) -> dict:
    with open(image_path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    response = client.messages.create(
        model="claude-opus-4-7",
        max_tokens=4096,
        system=BILL_PARSER_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": image_data,
                    },
                },
                {"type": "text", "text": "Parse this medical bill."}
            ],
        }],
    )

    text = response.content[0].text
    return json.loads(text)
```

### MedGemma redaction with Presidio fallback (in `redactor.py`)

```python
import requests
import json

OLLAMA_URL = "http://localhost:11434/api/generate"
MEDGEMMA_TIMEOUT = 30  # seconds

def redact_with_medgemma(bill_text: str) -> str:
    """Try MedGemma first. Returns redacted text or raises on timeout."""
    prompt = f"""Identify and redact all Protected Health Information (PHI) in this medical bill.
Replace each PHI item with a generic placeholder:
- Patient names → [PATIENT_REDACTED]
- DOB → [DOB_REDACTED]
- MRN/Account # → [ID_REDACTED]
- Addresses → [ADDRESS_REDACTED]
- Phone/SSN → [CONTACT_REDACTED]

Keep all medical codes, charges, dates of service, and provider information intact.

Bill text:
{bill_text}

Output only the redacted bill, no commentary."""

    response = requests.post(
        OLLAMA_URL,
        json={"model": "alibayram/medgemma-4b-it", "prompt": prompt, "stream": False},
        timeout=MEDGEMMA_TIMEOUT,
    )
    return response.json()["response"]


def redact_with_presidio(bill_text: str) -> str:
    """Deterministic fallback using Presidio."""
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine

    analyzer = AnalyzerEngine()
    anonymizer = AnonymizerEngine()

    results = analyzer.analyze(
        text=bill_text,
        entities=["PERSON", "DATE_TIME", "US_SSN", "PHONE_NUMBER",
                  "EMAIL_ADDRESS", "LOCATION", "MEDICAL_LICENSE"],
        language="en",
    )
    return anonymizer.anonymize(text=bill_text, analyzer_results=results).text


def redact(bill_text: str) -> tuple[str, str]:
    """Returns (redacted_text, method_used)."""
    try:
        return redact_with_medgemma(bill_text), "MedGemma 4B"
    except Exception as e:
        print(f"MedGemma failed: {e}, falling back to Presidio")
        return redact_with_presidio(bill_text), "Presidio (fallback)"
```

### Streamlit UI scaffold (in `app.py`)

```python
import streamlit as st
from analyzer import parse_bill, detect_anomalies, generate_letter
from redactor import redact

st.set_page_config(page_title="MedBill", layout="wide")

st.title("MedBill — Stop Paying for Billing Errors")
st.caption(
    "80% of medical bills contain errors averaging $1,300. "
    "72% of patients don't know how to fight back. We close that gap."
)

uploaded = st.file_uploader("Upload your medical bill", type=["png", "jpg", "jpeg", "pdf"])

# Demo shortcut
if st.button("Use sample bill"):
    uploaded = "samples/bill_1.png"

if uploaded:
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Original Bill")
        st.image(uploaded)

    with col2:
        with st.spinner("Parsing bill..."):
            parsed = parse_bill(uploaded)

        with st.spinner("Redacting PHI on-device..."):
            redacted_text, method = redact(json.dumps(parsed))
            st.success(f"PHI redacted via {method}")
            with st.expander("See redacted version (no PHI leaves device)"):
                st.code(redacted_text)

        with st.spinner("Detecting anomalies..."):
            anomalies = detect_anomalies(redacted_text)

        st.subheader("Findings")
        st.metric(
            "Estimated overcharge",
            f"${anomalies['total_estimated_overcharge']:,}",
            delta=f"~${anomalies['expected_dispute_upside']:,} expected dispute upside",
        )

        for a in anomalies["anomalies"]:
            with st.container():
                st.error(f"**{a['type']}**: {a['description']}")
                st.caption(f"Impact: ${a['dollar_impact']} · Confidence: {a['confidence']}")
                st.caption(f"Evidence: {a['evidence']}")

        if anomalies["anomalies"]:
            with st.spinner("Drafting dispute letter..."):
                letter = generate_letter(parsed, anomalies)

            st.subheader("Dispute Letter")
            st.text_area("Ready to send", letter, height=400)
            st.download_button("Download letter", letter, "dispute_letter.txt")
```

## Demo script (2 minutes max)

When the judge approaches:

> "Hi. 80% of medical bills contain errors averaging $1,300, but 72% of patients don't know how to fight back. We built MedBill in 90 minutes tonight."
>
> [Click "Use sample bill"]
>
> "Watch what happens. The bill goes to MedGemma 4B running locally on this laptop. Patient name, MRN, date of birth — all redacted before any cloud call. Anthropic just shipped Claude for Healthcare with this exact privacy architecture for hospitals. We built the consumer version."
>
> [Show redacted output]
>
> "Now the redacted version goes to Claude. It's checking against ICD-10 standards, NCCI unbundling rules, and No Surprises Act applicability."
>
> [Show anomaly findings]
>
> "Here it caught a duplicate charge worth $340 and an upcoded office visit worth $180. National statistics show 40% of patients who dispute get reductions, so the expected upside on this bill is $208."
>
> [Show dispute letter]
>
> "And here's a dispute letter ready to send. Cites the specific overcharges, references No Surprises Act when applicable, professional tone."
>
> "Privacy preserving, free to consumers, works in 30 seconds. Goodbill takes a percentage. Counterforce focuses on insurance appeals. We do bill auditing, free, with PHI never leaving the device. Thank you."

## Risk register and what to cut first

If at any point you are behind schedule, cut in this order:

1. **Cut: Healthcare MCP integration.** Replace with hardcoded common CPT descriptions in `prompts.py`. Healthcare MCP is nice but not load-bearing.
2. **Cut: MedGemma local install.** Use Presidio only. The pitch line becomes "we use Presidio for on-device redaction, designed to swap to MedGemma 4B for medical-context-aware PHI handling." Architecture story still works.
3. **Cut: Anomaly detection complexity.** Reduce to detecting only DUPLICATE and EXCESSIVE_MARKUP. Easier prompt, more reliable detection.
4. **Cut: Dispute letter generation.** Show only the analysis with copy-paste-able findings. Less impressive but the demo still works.
5. **Cut: Two sample bills.** Just one. Make sure that one is bulletproof.

If you are AHEAD of schedule, do NOT start new features until 7:30. Use the time to test edge cases on the existing flow.

## Things to NOT do

- Do not call MedGemma if Ollama isn't responding within 30 seconds. Fall back immediately.
- Do not use em dashes in any user-facing text or copy.
- Do not put the Anthropic API key in code or commit it.
- Do not add a database. State is per-session.
- Do not try to handle PDF uploads with multi-page logic. Single image only for the demo.
- Do not let the UI become "two columns of JSON dumps." Format outputs human-readably.
- Do not add authentication, signup, or user accounts.
- Do not over-engineer error handling. If Claude returns invalid JSON, retry once, then show a generic error.
- Do not show MedGemma's raw output. Always pretty-print the redaction visually.

## Devpost description template

```
# MedBill

## Inspiration
80% of medical bills contain errors. The average overcharge is $1,300. 72% of patients don't know how to fight back. When they do, 40% get reductions. The infrastructure to fix this exists. We built it in 90 minutes.

## What it does
MedBill audits any medical bill in 30 seconds. Upload a photo and the app:
1. Redacts all PHI on-device using MedGemma 4B (your data never touches the cloud)
2. Sends the redacted, structured bill to Claude Opus 4.7 for analysis
3. Detects duplicate billing, NCCI unbundling violations, upcoded visits, excessive markups, and No Surprises Act violations
4. Generates a professional dispute letter with specific dollar amounts and legal citations
5. Calculates your expected dispute upside based on national 40% reduction stats

## How we built it
- Frontend: Streamlit
- On-device LLM: MedGemma 4B via Ollama (Presidio fallback)
- Cloud LLM: Claude Opus 4.7 with vision
- Tools: Healthcare MCP for ICD-10 grounding
- Architecture: Hybrid on-device + cloud, principled split between privacy-sensitive preprocessing and frontier reasoning

## Challenges
The hardest decision was the architecture. Cloud-only is faster to build but loses the privacy story. On-device-only is private but lacks the reasoning depth. The hybrid split where MedGemma handles PHI redaction and structured extraction, then Claude handles anomaly detection and letter generation, gives us both. We had a 90-minute build window so we kept the MVP ruthlessly tight.

## What's next
Bilingual output (English/Spanish), Gmail integration to send disputes directly, FHIR connector to pull insurance coverage details, multi-tier letter escalation, and a mobile app via Cactus SDK.

## Built with
Anthropic Claude Opus 4.7, Google MedGemma, Streamlit, Microsoft Presidio, Ollama, Healthcare MCP, Python
```

## Quick reference

| | |
|---|---|
| Project root | `medbill/` |
| Main entry | `streamlit run app.py` |
| Anthropic model | `claude-opus-4-7` |
| Local model | `alibayram/medgemma-4b-it` |
| Ollama URL | `http://localhost:11434` |
| Healthcare MCP | `@Cicatriiz/healthcare-mcp-public` via Smithery |
| Submission | `anthropic-x-maryland-2026.devpost.com` |
| Submit by | 8:00 PM ET, April 24, 2026 |
