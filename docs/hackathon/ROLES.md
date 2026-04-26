# MedBill — Role Assignments

Four Claude instances working in parallel on clearly separated files. Interfaces are already scaffolded in the repo. Do not rename functions or modules without coordinating.

**Time budget:** finish by 7:55 PM ET. Submit on Devpost by 8:00 PM.

---

## Shared context (every role must read this first)

Give every Claude instance access to:
- `CLAUDE.md` — product brief and original plan
- `/Users/rayhan/.claude/plans/understand-this-think-critically-radiant-pebble.md` — the critical review of the plan; the fixes in it are the spec for this build
- This file (`ROLES.md`)

We are on **Option B**: Presidio-only on-device redaction, text-based bill input. Do **not** claim MedGemma is running unless someone actually wires it up. The pitch is "PHI is redacted on this device before any cloud call" — true under the current architecture.

### Stable interface contracts — do not change without team sign-off

| Symbol | File | Shape |
|---|---|---|
| `redact(text)` | `redactor.py` | `-> (redacted_text: str, method: str)` |
| `parse_bill_text(text)` | `analyzer.py` | `-> bill: dict` |
| `detect_anomalies(bill)` | `analyzer.py` | `-> anomalies: dict` |
| `generate_letter(bill, anomalies)` | `analyzer.py` | `-> letter: str` |
| `BILL_PARSER_PROMPT`, `anomaly_detector_prompt()`, `LETTER_GENERATOR_PROMPT`, `CPT_REFERENCE`, `DISCLAIMER_TEXT` | `prompts.py` | exported |

Claude model id: `claude-opus-4-7`. No em dashes in user-facing copy. No legal-advice claims anywhere.

---

## Role 1 — Analyzer Engineer

**Owns:** `analyzer.py`, `prompts.py`

**Goal:** Three Claude-backed functions that the UI can call and get reliable output from.

**Do:**
1. Run the scaffold against `samples/bill_1.txt` piped through `redactor.redact()`. Confirm `parse_bill_text` returns valid JSON matching the schema.
2. Run `detect_anomalies` on the parsed bill. Confirm it returns **at least 2 HIGH-confidence anomalies** on `bill_1`. If it does not, strengthen `_ANOMALY_PROMPT_TEMPLATE` in `prompts.py` with inline examples referencing the demo bill's codes. Do **not** change the JSON schema.
3. Run `generate_letter`. Confirm the letter cites at least one CPT code and one dollar figure, and that the No Surprises Act is invoked only when an NSA_VIOLATION anomaly is present in the HIGH-confidence filtered list.
4. Extend `CPT_REFERENCE` only if the demo bill introduces new codes.

**Done when:**
- End-to-end pipeline on `samples/bill_1.txt` completes in under 30 seconds and prints a letter.
- At least 2 HIGH-confidence anomalies returned, `total_estimated_overcharge > 0`.

**Do not touch:** `app.py`, `redactor.py`, files in `samples/`.

---

## Role 2 — UI Engineer

**Owns:** `app.py`

**Goal:** Streamlit UI that demos in under 60 seconds and looks credible on a projector.

**Do:**
1. Launch `streamlit run app.py`. Click "Use sample bill". Verify all five panels render.
2. Tighten visual layout: headline stat, disclaimer, two-column body, sidebar input, findings with metrics, letter at the bottom with download.
3. Confirm `@st.cache_data` is keyed correctly on input text so interactions do not re-hit Claude.
4. Handle failures visibly: if `parse_bill_text` returns invalid JSON, show a friendly error and a retry button. One retry max, then show "try a different bill".
5. Optional polish: a "How this works" expander in the sidebar (already scaffolded) and a small architecture diagram.

**Done when:**
- Click "Use sample bill" → redaction visible within 3s → parse + anomalies + letter within 45s total.
- No exceptions in the Streamlit console on the sample flow.
- Sidebar interactions after results appear do not re-hit Claude.

**Do not touch:** `analyzer.py`, `redactor.py`, `prompts.py`.

---

## Role 3 — Redaction + Fixture Engineer

**Owns:** `redactor.py`, `samples/bill_1.txt`, `samples/bill_1.png` (generate), `samples/README.md`

**Goal:** On-device redaction works visibly on the demo bill. A PNG rendering of the fixture exists for image-path judges.

**Do:**
1. Run `python -c "from redactor import redact; print(redact(open('samples/bill_1.txt').read())[0])"`. Confirm name, DOB, MRN, account number, address, and phone are all replaced with `<PERSON>`, `<DATE_TIME>`, etc.
2. If any PHI leaks, extend `_PHI_ENTITIES` in `redactor.py`. Prefer adding entities over editing the fixture.
3. Render `samples/bill_1.txt` to `samples/bill_1.png` using Pillow with a monospaced font. Target 900x1400 px, legible at demo zoom. Keep a script at `scripts/render_sample.py` so anyone can regenerate it.
4. Keep `samples/README.md` accurate about which planted anomalies exist and why.

**Done when:**
- Redacted output of `bill_1.txt` contains zero readable PHI.
- `samples/bill_1.png` exists, legible, monospace.

**Do not touch:** `analyzer.py`, `app.py`, `prompts.py`.

---

## Role 4 — Demo + Submission Engineer

**Owns:** `DEMO_SCRIPT.md`, `DEVPOST.md`, final end-to-end verification, backup demo video

**Goal:** Bulletproof the demo and hit submit on time.

**Do:**
1. Write `DEMO_SCRIPT.md`: a 2-minute script anchored to the stats in `CLAUDE.md`. Walk through the five panels in order. No em dashes. No claims of features that are not shipping in this build.
2. Write `DEVPOST.md`: Inspiration / What it does / How we built it / Challenges / What's next / Built with. List only components that actually ship. Presidio is in; MedGemma goes in "What's next" unless Role 1 or 3 wires it up.
3. Run the full flow at 7:40 PM ET. If any panel fails, cut it per the risk register in the critical review.
4. Record a 60-second screen recording of a clean run as the backup demo video. Save as `demo.mp4` (gitignored).
5. Submit on Devpost (`anthropic-x-maryland-2026.devpost.com`) by 7:55 PM ET. Paste `DEVPOST.md`. Attach `demo.mp4`.

**Done when:**
- Devpost submission confirmed green before 7:57 PM ET.
- `demo.mp4` plays back cleanly on the presentation laptop.

**Do not touch:** code files. This is integration and comms.

---

## Coordination protocol

- One commit per role, keep messages short (`analyzer: tighten anomaly detection`).
- If you need to change a shared interface, post in the team channel and wait 60s for objections.
- If blocked waiting on another role, pivot to polish or your own fixture work. Do **not** edit another role's files.
- **7:30 PM ET hard stop on new features.** Roles 1 through 3 switch to fixing whatever Role 4 finds in the integration pass.
- **7:45 PM ET last-call cut.** Anything still broken gets cut per the risk register, not patched.
