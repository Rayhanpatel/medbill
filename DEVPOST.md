# MedBill

**Stop paying for medical billing errors. Audit any bill in under a minute, with patient privacy preserved on-device.**

## Inspiration

80% of medical bills contain at least one error. The average overcharge on bills over $10,000 is $1,300. 72% of patients do not know how to fight back, and only 0.1% of marketplace claims are appealed despite high denial rates. Of those who do dispute, around 40% get reductions or full eliminations of disputed charges. The information asymmetry is enormous, the legal mechanisms exist (No Surprises Act, itemized review rights), and the patient-facing tools to use them are absent. We built MedBill to close that gap.

## What it does

MedBill audits a medical bill and produces three things in under a minute:

1. **A privacy-preserving redaction pass** that runs entirely on the user's device. Patient names, dates of birth, MRN, account numbers, addresses, and phone numbers are stripped before any cloud call.
2. **An anomaly report** with dollar impact and confidence levels for each finding. Detects duplicate billing, NCCI unbundling, upcoded E/M visits, charges more than 3x the Medicare reference rate, No Surprises Act violations, and phantom charges inconsistent with the listed diagnoses.
3. **A dispute letter** drafted from high-confidence findings only, citing specific CPT codes and dollar amounts. Invokes the No Surprises Act (Public Law 116-260, Title I) only when the bill explicitly shows both emergency services AND out-of-network status. Uses bracketed placeholders for patient details so the user fills in name, address, and signature before sending.

On a synthetic ER bill with planted anomalies, the system flagged 11 HIGH-confidence findings totaling $9,633 in disputable charges and produced a publishable dispute letter in 62 seconds end-to-end.

## How we built it

**Architecture: hybrid on-device plus cloud, with a hard privacy boundary.**

- **On-device redaction:** Google MedGemma 4B (a medical-domain instruction-tuned model) runs locally via Ollama as the primary PHI redactor. A regex pre-pass catches bill-specific identifiers like MRN and account number. Microsoft Presidio runs as a deterministic safety net behind both. If MedGemma is unreachable or strips CPT codes (we sanity-check that 70% of input codes survive), the pipeline falls back to Presidio plus regex without breaking the privacy story.
- **Cloud reasoning:** Claude Opus 4.7 receives only the redacted text. Three calls per bill: structured parse, anomaly detection with a hardcoded CPT/Medicare reference table injected as context, and dispute letter generation. The letter generator only includes HIGH-confidence anomalies and only invokes the No Surprises Act when the explicit prerequisites are present in the parsed bill.
- **UI:** Streamlit with five clearly labeled panels (original bill, on-device redaction, structured parse, findings, dispute letter), `@st.cache_data` on every Claude call so reruns do not re-bill the API, and a visible disclaimer that the output is an AI-generated draft and not legal advice.

The whole stack runs in a Python 3.12 venv with about 100 MB of dependencies plus a 2.5 GB MedGemma model. Total cost per bill audit: roughly $0.40 in API spend.

## Challenges we ran into

The hardest decision was the **architecture, not the code**. The original plan had the bill image going straight to Claude vision for parsing, with redaction happening on the JSON that came back. That contradicted the "PHI never leaves the device" pitch line: by the time the redactor ran, the cloud had already seen the entire bill image with full PHI. We caught this in the first design review and pivoted to text input plus on-device redaction before any cloud call. The privacy story is now true.

A second sharp edge: Microsoft Presidio's default entity recognizers are too greedy on medical bills. The `DATE_TIME` matcher absorbed CPT codes adjacent to service dates (`2026-03-18 80048` became `<DATE_TIME>`), and the `US_DRIVER_LICENSE` matcher false-positived on the ICD-10 code `J06.9`. Both broke downstream anomaly detection. We narrowed the entity list and added explicit regex pre-passes for DOB, MRN, account number, and patient ID. Result: zero PHI leaks on our test fixture and 9 of 9 CPT/ICD codes preserved.

A third decision was the dispute letter prompt. An earlier draft would invoke the No Surprises Act on any out-of-network charge or any emergency charge alone, which is a misreading of the statute. We tightened the prompt so the NSA paragraph appears only when the parsed bill shows BOTH `is_emergency = true` AND `is_out_of_network = true`. Fewer false legal claims, more credibility.

## Accomplishments that we are proud of

- **The privacy boundary is real, not theatrical.** A judge can read `redactor.py` end-to-end and confirm no PHI leaves the device. The method label that appears in the UI changes based on which path actually ran.
- **The pipeline is verifiably honest about its own limits.** The disclaimer is visible above every result. The dispute letter only cites HIGH-confidence anomalies and skips MEDIUM and LOW. Tests confirm zero false positives on a clean bill.
- **Built and verified end-to-end inside the 90-minute window** with a working fallback path, ~$1 of API spend during development, and a deterministic synthetic test fixture.

## What we learned

The biggest lesson was that the marketing claim drives the architecture, not the other way around. Once we committed to "PHI never leaves the device" as the differentiator, every shortcut that violated it had to be cut, regardless of how much faster it would have been. That tension is the central design choice for any consumer-facing health app, and it shaped every other decision in this build.

We also learned how much load-bearing reference data does for an LLM. Telling Claude to detect "excessive markup" without a Medicare rate is asking it to bluff. Inject a small CPT-to-Medicare lookup table as context and the same model produces grounded, defensible findings with the actual benchmark cited in the evidence string.

## What's next

- **Image upload with on-device OCR.** Pytesseract or Apple's Vision framework so users can photograph a paper bill instead of pasting text. The pipeline downstream of OCR is unchanged.
- **Healthcare MCP for ICD-10 grounding.** Replace the static CPT/Medicare table with live tool calls to the public Healthcare MCP for code validation and FDA drug info.
- **Bilingual output (English/Spanish).** The 50% of consumers who avoid care because bills confuse them are not all English speakers.
- **Three-tier letter escalation.** Polite, firm, and full-NSA-invocation drafts so users can match tone to the response they get.
- **Direct submission integration.** Send dispute letters via Gmail or printable PDF without copy-paste.
- **FHIR connector** to pull insurance coverage details and reconcile the bill against EOB.

## Built with

- **Anthropic Claude Opus 4.7** (model id `claude-opus-4-7`) for structured parsing, anomaly detection, and dispute letter drafting
- **Google MedGemma 4B** (`alibayram/medgemma:4b`) running locally via Ollama for medical-context-aware on-device PHI redaction
- **Microsoft Presidio** (`presidio-analyzer`, `presidio-anonymizer`) as the deterministic on-device safety net
- **Streamlit** for the UI
- **Ollama** for local LLM serving
- **spaCy** (`en_core_web_lg`) for Presidio's NER backbone
- **Python 3.12**

Track: #1 Health and Wellbeing. Anthropic x Maryland Hackathon, UMD CBC, April 24, 2026.
