# MedBill — 2-Minute Demo Script

Read it cold once, then deliver from memory. Every line maps to something visible on screen.

**Setup before approaching the judge:**
- Streamlit already running at `http://localhost:8501`
- "Use sample bill" already clicked once so results are cached (instant on second click)
- Sidebar visible, browser zoomed to 110%
- Backup `demo.mp4` queued in case the laptop hiccups

---

## 0:00 to 0:15 — Hook (no clicking yet)

> "80% of medical bills contain errors averaging $1,300. 72% of patients do not know how to fight back. The 40% who do dispute get reductions. The infrastructure to fix this exists. We built it tonight in 90 minutes."

[Pause. Click "Use sample bill" in the sidebar.]

## 0:15 to 0:40 — The privacy boundary (Panel 2)

[Scroll to "Redacted on-device" panel.]

> "Watch what happens. The bill text goes through MedGemma 4B, a medical-domain language model running locally on this laptop, then through Microsoft Presidio as a safety net. Patient name, date of birth, MRN, account number, address, phone, all redacted before any cloud call."

[Point at the green "PHI redacted via MedGemma + Presidio (on-device). No PHI leaves this device" banner.]

> "Anthropic just shipped Claude for Healthcare with this exact privacy architecture for hospitals. We built the consumer version in 90 minutes."

## 0:40 to 1:15 — The findings (Panel 4)

[Scroll to "Findings".]

> "Now the redacted text goes to Claude Opus 4.7. It checks against ICD-10 standards, NCCI unbundling rules, Medicare reference rates, and No Surprises Act applicability."

[Point at the dollar metric.]

> "On this bill: 10,006 dollars in disputable charges. Eleven high-confidence findings."

[Scroll through 2 or 3 anomaly cards.]

> "It caught a duplicate basic metabolic panel billed twice on the same date. It caught an unbundling violation where 80048 is a component of 80053 already on the bill. It caught the emergency-room charge billed at full rates while the visit was out-of-network, which is a No Surprises Act violation."

## 1:15 to 1:45 — The letter (Panel 5)

[Scroll to "Dispute letter".]

> "Here is a dispute letter ready to send. It cites the specific CPT codes, the specific dollar amounts, the Medicare benchmarks, and invokes the No Surprises Act because this bill meets the legal prerequisites: emergency services and out-of-network. The letter only includes the high-confidence findings. It is professional, evidence-based, and the user fills in their name and signs."

[Click "Download letter" so the judge sees it produces a real file.]

> "Patients who dispute get reductions about 40% of the time. The expected recovery on this bill is real money."

## 1:45 to 2:00 — Close

> "Privacy preserving by construction. Free to consumers. Works in about a minute. Goodbill takes a percentage. Counterforce focuses on insurance appeals. We do consumer-side bill auditing with patient health information that never leaves the device. Thank you."

---

## If the judge asks follow-up questions

**"Why no photo upload?"**
> "Patient privacy is the architectural commitment. To accept photos without sending raw PHI to the cloud, the OCR also has to run on-device. That is the next step, with pytesseract or Apple's Vision framework. We chose to make the redaction pipeline solid first and ship it with text input."

**"How does this not just cost you money in API calls?"**
> "Per-bill cost is about 40 cents in API spend. The product economics work as a B2B licensing model for patient advocates and unions, or as a freemium consumer product where the free tier covers basic auditing. The 220 billion dollars in US medical debt is the addressable problem; even a small slice is enough to fund the API budget many times over."

**"What if Claude hallucinates a finding?"**
> "Three guards. First, anomaly detection only writes findings as HIGH-confidence when the pattern is unambiguous, like an exact duplicate CPT or a charge above 3 times the Medicare benchmark from the reference table we inject. Second, the dispute letter only cites HIGH-confidence findings, never MEDIUM or LOW. Third, the visible disclaimer above every result tells the user this is a draft to review, not legal advice."

**"What if the user pastes a clean bill?"**
> "Tested. Zero anomalies, zero overcharge, no letter generated. The detector does not invent findings."

---

## Backup plan

If `streamlit run app.py` is broken when the judge approaches:
1. Open `demo.mp4` in QuickTime, full-screen, autoplay.
2. Talk over it with the same script. Pause at the findings panel for the dollar number.
3. If the video is missing too, narrate over the printed dispute letter.

If MedGemma is unavailable mid-demo, the method label changes to `Presidio (on-device, MedGemma unavailable)` automatically. The pitch becomes: "MedGemma is the primary path; this run is using the deterministic fallback. The privacy boundary is unchanged."
