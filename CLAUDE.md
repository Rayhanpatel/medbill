# MedBill — Project Context for Claude Code

> If you're a future Claude session resuming work on this repo, read this first. It's the canonical handoff. The original hackathon brief is preserved at [docs/hackathon/](docs/hackathon/) for historical reference.

**Last updated:** 2026-04-26
**Status:** post-hackathon, Tier 1+2 hardening complete, Phase A about to start.

---

## What MedBill is

An AI tool that audits a medical bill, finds overcharges, and drafts a dispute letter. The differentiator is **a real privacy boundary, not theatrical**: patient PHI is redacted on-device (MedGemma 4B + regex + Presidio) before any cloud call. Claude does the financial and legal reasoning over redacted text only.

Anchoring stats:

- 80% of medical bills contain errors averaging $1,300
- 72% of patients don't know how to fight back
- ~40% of patients who dispute get reductions
- $220B total US medical debt, 100M Americans

The hackathon submission (Devpost + GitHub commit `8aff544`) is the web-app MVP. We're now extending it to a real product. Strategic direction is in `_internal/STRATEGY_TWO_OR_THREE_APPS.md`: ship the patient app through Phase B, then build a patient-advocate professional dashboard on the same engine. iOS-first, charity-care application autopilot as the wedge.

---

## Current architecture

```text
Bill input (paste / sample / WebRTC photo / file upload)
        │
        ▼
On-device pipeline (no PHI to cloud)
        │   1. Tesseract OCR (only if image input)
        │   2. MedGemma 4B (Ollama, alibayram/medgemma:4b)
        │   3. Regex pre-pass (digit-anchored value group; T1.3)
        │   4. Microsoft Presidio + NSDataDetector
        ▼
Redacted text crosses the boundary
        ▼
Claude Opus 4.7 (claude-opus-4-7) via tool-use
        │   - parse_bill_text  → submit_parsed_bill tool
        │   - detect_anomalies → submit_audit_report tool
        │     + code-side NSA gate (T1.2)
        │   - generate_letter  → freeform text, HIGH-confidence anomalies only
        │   System prompts cached via cache_control: ephemeral (T2.2)
        ▼
UI shows 5 panels: Original / Redacted / Parsed / Findings / Letter
```

Pipeline cost ≈ $0.40 per bill audit, ~70-90s wall time. Verified on the synthetic fixture: 10+ HIGH-confidence anomalies, NSA correctly invoked when bill is ER + out-of-network, dispute letter ~4400 chars.

---

## File layout

```text
.
├── CLAUDE.md                     ← this file
├── README.md                     ← public-facing GitHub readme (hackathon-era)
├── analyzer.py                   ← Claude calls (tool-use), NSA gate, lazy client
├── app.py                        ← Streamlit UI, WebRTC capture, multi-strategy OCR
├── prompts.py                    ← prompts + CPT/Medicare reference + disclaimer
├── redactor.py                   ← MedGemma + regex (digit-anchored) + Presidio
├── requirements.txt
├── .env.example                  ← real .env is gitignored
├── samples/
│   ├── bill_1.txt                ← synthetic fixture, 5 planted anomalies
│   └── README.md
├── test_data/                    ← real-shaped synthetic ER bill (HTML/PNG/PDF + notes)
├── tests/                        ← 32 pytest tests, 31 offline + 1 slow E2E
│   ├── conftest.py               ← --run-slow flag
│   ├── test_redactor.py          ← PHI in/out, false-positive guards, CPT preservation
│   ├── test_analyzer.py          ← lazy import, tool schemas
│   ├── test_nsa_gate.py          ← all 4 (emergency, OON) combinations
│   └── test_pipeline_smoke.py    ← @pytest.mark.slow, full E2E (~$0.40)
└── docs/
    └── hackathon/                ← original hackathon submission docs (historical)
        ├── DEVPOST.md
        ├── DEMO_SCRIPT.md
        ├── ROLES.md
        └── SCREEN_RECORDING_SCRIPT.md

# Below this line is gitignored, local-only — never push:
├── _internal/                    ← handoff docs
│   ├── CONTEXT.md                ← full chronological project history
│   ├── PLAN.md                   ← active near-term plan (Tier 0/1/2)
│   ├── PHASES_PATIENT.md         ← multi-week iOS roadmap (Phase A-D)
│   ├── PHASES_DOCTOR.md          ← deferred plan-if-we-go-with-doctors
│   └── STRATEGY_TWO_OR_THREE_APPS.md  ← second-product decision doc
├── MedBill-iOS/                  ← native iOS port WIP
│   ├── MedBill/                  ← SwiftUI app (4 Views, 5 Services, 3 Models)
│   └── proxy/                    ← Cloudflare Worker (TS), holds Anthropic key
├── 172.20.10.2+3.pem             ← mkcert dev cert
├── 172.20.10.2+3-key.pem
├── .env                          ← real ANTHROPIC_API_KEY
└── .venv/
```

**Hard rule: do not push `_internal/`, `MedBill-iOS/`, `*.pem`, or `.env` to the public repo at github.com/Rayhanpatel/medbill.** They contain WIP, real API keys, or strategic docs not meant for public view. The `.gitignore` already excludes them; never override with `git add -f`.

---

## How to run

### One-time setup

```bash
# System deps
brew install ollama tesseract
ollama serve &
ollama pull alibayram/medgemma:4b

# Python env
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m spacy download en_core_web_lg

# API key
cp .env.example .env
# edit .env: ANTHROPIC_API_KEY=sk-ant-...
```

### Daily run (laptop only)

```bash
set -a && . ./.env && set +a
.venv/bin/streamlit run app.py
```

Open `http://localhost:8501`. Click **Use sample bill**.

### iPhone Safari demo (HTTPS via mkcert)

Pre-warm Ollama (`ollama run alibayram/medgemma:4b "ping"`) then:

```bash
.venv/bin/streamlit run app.py \
  --server.address 0.0.0.0 \
  --server.sslCertFile 172.20.10.2+3.pem \
  --server.sslKeyFile  172.20.10.2+3-key.pem
```

Mac is `10.0.0.75` on home Wi-Fi (cert covers home + iPhone hotspot + localhost). On iPhone Safari → `https://10.0.0.75:8501`. The mkcert root CA is already trusted on the dev iPhone (Settings → General → About → Certificate Trust Settings).

If WebRTC capture fails on home Wi-Fi (router AP isolation), reconnect to iPhone Personal Hotspot. The cert covers `172.20.10.2` too.

### Tests

```bash
.venv/bin/pytest tests/ -q                 # 31 fast tests, no API, ~30s
.venv/bin/pytest tests/ -q --run-slow      # +1 E2E test, ~$0.40, ~95s
```

---

## What changed since the hackathon submission (commit `8aff544`)

### Tier 1 — hardening (analyzer.py, redactor.py, app.py)

- **T1.1 — Lazy `_get_client()` + retry helper.** Module imports clean without `ANTHROPIC_API_KEY`. One-retry on `RateLimitError`. (Defended `_extract_json` later removed in T2.1.)
- **T1.2 — Code-side NSA gate.** `_filter_nsa_anomalies()` drops `NSA_VIOLATION` anomalies unless the bill is BOTH `is_emergency` AND `is_out_of_network`. Trust-but-verify against the model hallucinating `is_out_of_network`.
- **T1.3 — Tightened `_PRE_PASS_PATTERNS` value group.** Required digit-anchored uppercase IDs (`(?=[A-Z0-9\-]*\d)[A-Z0-9][A-Z0-9\-]{2,29}\b`). Eliminated false positives like "Account info will be provided" → "info" no longer redacts.
- **T1.4 — Bounded `@st.cache_data`.** All five Streamlit caches now have `max_entries` + `ttl`. OCR cache: 10 entries, 600s. Text caches: 20 entries, 3600s.

### Tier 2 — structural

- **T2.1 — Tool-use migration.** Parse and detect now use Anthropic tool-use (`submit_parsed_bill`, `submit_audit_report`). `_extract_json` removed entirely. Schema enforcement is at the API layer.
- **T2.2 — Prompt caching.** System prompts marked with `cache_control: {"type": "ephemeral"}`. The long anomaly system prompt with the CPT block (~3600 tokens) is the one that meaningfully caches.
- **T2.3 — Pytest suite.** `tests/`, 32 tests. 31 offline (no API, no network), 1 `@pytest.mark.slow` (gated by `--run-slow`).

### App-level

- **WebRTC capture** in `app.py` for high-res phone photos (`st.camera_input` is sandboxed to ~640px on iOS Safari; WebRTC requests 1920x1080 ideal).
- **Multi-strategy OCR** in `cached_ocr` (raw / grayscale / autocontrast, takes longest output).
- **Sparse-OCR debug UI** when Tesseract returns < 80 chars: shows the captured image and the raw OCR text inline.

### Infra

- mkcert leaf cert `172.20.10.2+3.pem` covers home Wi-Fi (`10.0.0.75`) + iPhone hotspot (`172.20.10.2`) + localhost. Root CA trusted on the dev iPhone.
- Ollama running locally, MedGemma 4B pulled. Pre-warm before time-sensitive use.

---

## Strategic direction (post-hackathon)

Per `_internal/STRATEGY_TWO_OR_THREE_APPS.md`, the recommended sequence is **Option 5 → Option 2**:

1. **Now → ~4 months:** ship the patient app through Phase B per `_internal/PHASES_PATIENT.md`. Wedge = charity-care application autopilot. iOS-first, on-device MedGemma, Cloudflare Worker proxy holds the API key.
2. **Months 4-6:** build the patient-advocate professional dashboard. Reuses ~70% of the patient engine. Network-effect into the consumer app.
3. **Month 6+:** consider the doctor app (`_internal/PHASES_DOCTOR.md`) only if both prior products are humming. Different platform, different privacy posture, ~30% code reuse.

This sequence is solo-buildable. The user's original "patient + doctor in parallel" is viable but requires a team and forks the codebase early.

---

## Pending work

### Tier 0 (still open)

- **T0.2 iPhone WebRTC E2E test.** Streamlit serves over HTTPS on `https://10.0.0.75:8501`. The user has to point their phone at it and capture `test_data/test_bill-1.png`. Can only be done with the physical phone.

### Phase A — iOS patient app wedge (~4-5 weeks per `_internal/PHASES_PATIENT.md`)

- **A1 — iOS port to "compiles and runs"** (week 1, USER ONLY — needs Xcode + real iPhone). Drag `MedBill-iOS/MedBill/` into a fresh Xcode iOS App project, add SPM packages (`mlx-swift-lm` ≥3.31.3, `swift-transformers` for `Hub`), enable Increased Memory Limit, build to a real iPhone with ≥8 GB RAM. Cross-check `OnDeviceRedactor.runVLM/runText` against current `MLXChatExample` for API drift.
- **A2 — Cloudflare Worker proxy hardening** (week 1, autonomous). Add HMAC signing, tighten daily quota to 20 sessions, add server-side boundary scrubber for SSN/MRN-shaped strings. Deploy via `wrangler deploy`.
- **A3 — Generalize the redactor.** Replace bill-specific 70%-CPT-preservation sanity check with placeholder-presence + length heuristic. Add `<EMPLOYER>`, `<INCOME_RANGE_…>`, `<TAX_ID>` placeholders. Test fixtures for pay stub, tax return, bank statement.
- **A4 — New parsers + charity-care eligibility math.** Five new prompts in `prompts.py` (`EOB_PARSER`, `PAYSTUB_PARSER`, `TAX_RETURN_PARSER`, `CHARITY_CARE_DRAFTER`, `HARDSHIP_STATEMENT`). Generalize `parse_bill_text → parse_doc(text, doc_type)`. Add `predict_charity_care_eligibility(profile, hospital_id)`.
- **A5 — Hospital templates for top 25 systems.** Data not code. Each in `hospitals/{slug}.json` with FAP thresholds, application URL, form fields, submission method.
- **A6 — Cold-open UX in SwiftUI.** Photo bill → on-device redaction → "Found $X in errors" + "$Y may be forgiven" → buttons.
- **A7 — GitHub Actions CI.** YAML for `pytest tests/ -q` on every PR.

What I (Claude) can do autonomously: A2, A3, A4, A7, parts of A5. What requires the user: A1, A6, hospital research for A5.

### Strategic decisions still open

Per the bottom of `_internal/STRATEGY_TWO_OR_THREE_APPS.md`:

1. Solo build or team? (drives sequential vs parallel)
2. Revenue urgency in <6 months?
3. Long-term brand: patient-side advocate or neutral healthcare AI platform?
4. Top 25 hospitals — which ones?

---

## Things to remember

- **Don't push** `_internal/`, `MedBill-iOS/`, `*.pem`, `.env`. Already gitignored.
- **`.env` has the real `ANTHROPIC_API_KEY`.** Never commit, never paste into chat (it leaked once via a Read tool result).
- **mkcert root CA is permanently trusted on the dev iPhone.** Any new leaf cert from the same mkcert install auto-trusts.
- **Streamlit doesn't auto-reload** without `watchdog`. Restart manually after edits, or `pip install watchdog` once.
- **`streamlit-webrtc` requires HTTPS.** Plain HTTP silently fails to grant camera permission on iOS Safari.
- **Ollama evicts idle models after ~5 min.** Pre-warm before time-sensitive use, or `OLLAMA_KEEP_ALIVE=30m` in the shell where you `ollama serve`.
- **API budget** ≈ $17.40 of $20 remaining. ~$0.40 per full pipeline run.

---

## When in doubt, read

- [_internal/CONTEXT.md](_internal/CONTEXT.md) — full chronological history, every pivot
- [_internal/PLAN.md](_internal/PLAN.md) — current active plan with completion status
- [_internal/PHASES_PATIENT.md](_internal/PHASES_PATIENT.md) — Phase A-D iOS roadmap
- [_internal/STRATEGY_TWO_OR_THREE_APPS.md](_internal/STRATEGY_TWO_OR_THREE_APPS.md) — why patient → advocate
- [README.md](README.md) — public-facing readme (hackathon-era, slightly stale on metrics)
- [docs/hackathon/](docs/hackathon/) — original demo script, Devpost copy, role plan
