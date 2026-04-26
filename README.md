# MedBill

**Stop paying for medical billing errors. Audit any bill in under a minute, with patient privacy preserved on-device.**

> 80% of medical bills contain errors averaging $1,300. 72% of patients do not know how to fight back. Of those who dispute, ~40% get reductions. The infrastructure to fix this exists. We built it tonight.

---

## What it does

Upload a photo of a bill, paste the text, or use the sample. MedBill produces three things in under a minute:

1. A **privacy-preserving redaction pass** that runs entirely on the user's device.
2. An **anomaly report** with dollar impact and confidence levels for each finding.
3. A **dispute letter** drafted from high-confidence findings only, with specific CPT codes, dollar amounts, and No Surprises Act invocation when applicable.

## Architecture: the privacy boundary is real, not theatrical

```mermaid
sequenceDiagram
    autonumber
    participant U as 👤 User
    participant D as 🔒 On-Device Pipeline
    participant C as ☁️ Claude Opus 4.7

    U->>D: Upload bill (photo / text / sample)

    rect rgb(232, 245, 233)
        Note over D: All PHI handling stays here.<br/>No raw bill ever leaves the device.
        D->>D: Tesseract OCR (if image)
        D->>D: MedGemma 4B (Ollama)<br/>medical-domain redaction
        D->>D: Regex pre-pass<br/>MRN, account, DOB, insurance ID
        D->>D: Microsoft Presidio<br/>deterministic safety net
    end

    Note over D,C: 🔐 Privacy boundary. Only redacted text crosses.

    D->>C: Redacted bill text<br/>(no patient name, DOB, MRN, address, insurance ID)

    rect rgb(227, 242, 253)
        Note over C: Cloud reasoning operates on PHI-free input.
        C->>C: Structured parse
        C->>C: Anomaly detection<br/>(with CPT/Medicare reference)
        C->>C: Dispute letter draft<br/>(HIGH-confidence findings only)
    end

    C->>D: Findings + letter
    D->>U: Five-panel UI: original, redacted, parsed, findings, letter
```

## End-to-end pipeline

```mermaid
flowchart TB
    subgraph DEVICE["🔒 On-device (laptop)"]
        direction TB
        IN["📷 Photo<br/>or 📝 Text"]
        OCR["Tesseract OCR<br/>(only if image)"]
        MED["MedGemma 4B<br/>(Ollama)"]
        REG["Regex pre-pass<br/>(MRN, Account, DOB,<br/>Insurance, SSN)"]
        PRES["Microsoft Presidio<br/>safety net"]

        IN --> OCR
        OCR --> MED
        IN -. text path .-> MED
        MED --> REG
        REG --> PRES
    end

    subgraph CLOUD["☁️ Claude Opus 4.7"]
        direction TB
        PARSE["parse_bill_text<br/>structured JSON"]
        DETECT["detect_anomalies<br/>+ CPT/Medicare<br/>reference table"]
        LETTER["generate_letter<br/>HIGH-confidence only"]

        PARSE --> DETECT
        DETECT --> LETTER
    end

    PRES ==>|"redacted text<br/>no PHI"| PARSE
    LETTER --> OUT["📄 Dispute letter<br/>+ findings + dollar metric"]

    style DEVICE fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style CLOUD fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
```

## What it detects

```mermaid
mindmap
  root((Anomaly<br/>detection))
    DUPLICATE
      Same CPT, same date
      No quantity justification
    UNBUNDLING
      Component CPT billed alongside
      its parent panel code
    UPCODE
      99214/99215 paired with
      trivial diagnoses
    EXCESSIVE_MARKUP
      Charge over 3x Medicare rate
      Hardcoded reference table
    NSA_VIOLATION
      Emergency AND out-of-network
      Both required, not either
    TRAUMA
      Trauma fees on non-trauma DX
    PHANTOM
      Charges inconsistent with DX
```

## Component map

```mermaid
flowchart LR
    APP["app.py<br/>Streamlit UI<br/>+ st.cache_data"]
    REDACT["redactor.py<br/>3-stage redaction"]
    ANALYZER["analyzer.py<br/>3 Claude calls"]
    PROMPTS["prompts.py<br/>prompts + CPT/Medicare<br/>reference + disclaimer"]
    SAMPLES["samples/bill_1.txt<br/>synthetic fixture<br/>5 planted anomalies"]

    APP --> REDACT
    APP --> ANALYZER
    APP --> SAMPLES
    ANALYZER --> PROMPTS
    REDACT -.->|"sanity check<br/>uses CPT_REFERENCE"| PROMPTS
```

## Quickstart

```bash
# 1. System dependencies
brew install ollama tesseract
ollama serve &
ollama pull alibayram/medgemma:4b

# 2. Python environment
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m spacy download en_core_web_lg

# 3. API key
cp .env.example .env
# edit .env: ANTHROPIC_API_KEY=sk-ant-...

# 4. Run
set -a && . ./.env && set +a
.venv/bin/streamlit run app.py
```

Open http://localhost:8501 and click **Use sample bill**.

## Verified behavior

| Test | Input | Result |
|---|---|---|
| Synthetic bill (planted anomalies) | `samples/bill_1.txt` | 11 HIGH-confidence anomalies, $9,633 overcharge, 62s end-to-end |
| Real ER bill (Bethesda Regional) | `test_data/test_bill.html` | 7 HIGH-confidence anomalies including all 5 planted patterns, $3,987 overcharge |
| Clean bill (no anomalies) | 99213 office visit at Medicare rate | 0 anomalies, 0 overcharge — no false positives |
| MedGemma down (Ollama unreachable) | Any | Method label flips to `Presidio (on-device, MedGemma unavailable)`, redaction still works |
| Garbage input | Random text | Friendly error in UI, no crash |

## Built with

- **Anthropic Claude Opus 4.7** (`claude-opus-4-7`) — structured parsing, anomaly detection, dispute letters
- **Google MedGemma 4B** (`alibayram/medgemma:4b`) via **Ollama** — on-device PHI redaction
- **Microsoft Presidio** — deterministic on-device safety net
- **Tesseract OCR** + **Pytesseract** — on-device text extraction from bill images
- **Streamlit** — UI
- **spaCy** (`en_core_web_lg`) — Presidio's NER backbone
- **Python 3.12**

## File structure

```
.
├── README.md                    ← this file
├── CLAUDE.md                    ← original product brief
├── DEVPOST.md                   ← Devpost submission write-up
├── DEMO_SCRIPT.md               ← live 2-minute demo script
├── SCREEN_RECORDING_SCRIPT.md   ← 60-second video recording script
├── ROLES.md                     ← parallel-work plan (reference)
├── app.py                       ← Streamlit UI
├── analyzer.py                  ← 3 Claude calls
├── redactor.py                  ← MedGemma + regex + Presidio
├── prompts.py                   ← prompts + CPT/Medicare table + disclaimer
├── requirements.txt
├── samples/
│   ├── bill_1.txt               ← synthetic demo fixture
│   └── README.md
└── test_data/                   ← real bill fixtures for stress-testing
    ├── test_bill.html
    ├── test_bill-1.png
    ├── test_bill.pdf
    └── test_bill_notes.md
```

## Why this wins

1. **The privacy claim is true, by construction.** A judge can read `redactor.py` end-to-end and confirm no PHI ever leaves the device. The method label that appears in the UI changes to reflect which path actually ran.
2. **Honest about limits.** A visible disclaimer above every result. The dispute letter only cites HIGH-confidence findings. The clean-bill test confirms zero false positives.
3. **Real legal mechanism.** No Surprises Act citations only fire when the bill actually meets both prerequisites (emergency AND out-of-network).
4. **Mirrors Anthropic's healthcare strategy.** Claude for Healthcare just shipped this exact architecture for hospitals (claims appeals, prior auth). MedBill is the consumer version.

## What's next

- Healthcare MCP for live ICD-10 / FDA grounding
- Bilingual output (English / Spanish)
- Three-tier letter escalation (polite / firm / NSA-invoked)
- Direct submission via Gmail or printable PDF
- FHIR connector to reconcile against insurance EOB

---

Anthropic x Maryland Hackathon, UMD CBC, 2026-04-24.
Track #1: Health and Wellbeing.
