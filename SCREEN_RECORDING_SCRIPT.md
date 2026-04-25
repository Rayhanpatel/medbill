# MedBill — 60-Second Screen Recording Script

For the Devpost video. Voice-over plus screen capture. Total ~145 narration words at moderate pace fits in 60 seconds.

---

## Pre-recording setup (do once before hitting record)

1. **Streamlit running** at http://localhost:8501
2. **Click "Use sample bill" once already** so all results are cached. The recording then plays back instantly with no spinner waits. (Streamlit's `@st.cache_data` persists across runs as long as the process keeps running.)
3. **Browser zoom: 110%**. Hide bookmarks bar (Cmd+Shift+B in Safari/Chrome).
4. **Window size: 1440x900** (Cmd+Shift+5 → "Record Selected Portion" → drag exactly that rectangle).
5. **Close Devpost and Slides tabs.** Only the MedBill tab visible.
6. **Quit menu-bar apps** that might pop notifications during recording.
7. **Test mic** at quiet level. Or skip narration and add captions in iMovie post.

## Recording rehearsal

Practice the full path once before recording:
1. Reload the page (Cmd+R) — should redraw all 5 panels in <2s thanks to cache
2. Smooth scroll from top to bottom, pausing at each panel for ~3s
3. Hover the **Download letter** button at the end

## Timeline (60 seconds total)

| Time | What is on screen | Narration |
|---|---|---|
| 0:00 to 0:05 | Top of page. Title "MedBill" + tagline + amber disclaimer banner visible. Cursor still. | "80% of medical bills contain errors averaging $1,300. Most patients don't know how to fight back." |
| 0:05 to 0:10 | Cursor moves to sidebar, clicks "Use sample bill". Page populates instantly (cached). | "MedBill audits any bill in under a minute, privately. Watch." |
| 0:10 to 0:18 | Scroll left column from "Original bill" panel down to **"2. Redacted on-device"**. Pause on the green banner: *"PHI redacted via MedGemma + Presidio (on-device). No PHI leaves this device."* | "The bill goes through MedGemma, a medical-domain language model running locally on this laptop. Then Microsoft Presidio as a safety net." |
| 0:18 to 0:26 | Slowly scroll the redacted text panel showing `<PERSON>`, `<DOB>`, `<ID>`, `<ADDR>`, `<PHONE>`, `<INSURANCE_ID_REDACTED>` tokens replacing the patient block. | "Patient name, date of birth, MRN, address, insurance number — all redacted before any cloud call." |
| 0:26 to 0:34 | Scroll right column to **"4. Findings"**. Camera lingers on the **$10,006 metric** and the **40% historical success** metric. | "Now the redacted text goes to Claude Opus 4.7. On this bill, ten thousand dollars in disputable charges. Eleven high-confidence findings." |
| 0:34 to 0:44 | Slowly scroll through 3 anomaly cards: **NSA_VIOLATION HIGH**, **DUPLICATE HIGH** (CPT 80048 twice), **UNBUNDLING HIGH**. | "Duplicate billing. Unbundling violations. No Surprises Act when out-of-network and emergency both apply." |
| 0:44 to 0:55 | Scroll to **"5. Dispute letter"**. Pause on the paragraph that invokes the No Surprises Act. Cursor hovers the **Download letter** button. | "Here's a dispute letter ready to send. Cites specific CPT codes, dollar amounts, and invokes the No Surprises Act when warranted." |
| 0:55 to 1:00 | Cursor stops on the **Download letter** button. Hold 2 seconds. Fade or hard cut. | "MedBill. Privacy preserving by construction. Free to consumers." |

## Recording tips

- **Move slowly.** Cursor jerks ruin the perception of speed. Use long sweeping scrolls.
- **Stop talking at 0:58.** Lets the visual finish without rushed narration.
- **No clicks during recording** except the initial "Use sample bill". The cached run means the panels populate instantly. Live runs would add 60s of waiting.
- **Capture at 1080p, 30fps.** Devpost reencodes anything higher.

## Post-record checklist

1. Trim to exactly 60 seconds in QuickTime (Edit → Trim).
2. Export as `demo.mp4`, H.264, AAC audio. Save to project root.
3. Sanity check: file size under 50 MB.
4. Optional: add captions for accessibility (the same narration text).

## Backup: silent version (if mic is unavailable)

Use the same timeline. Add captions at the bottom of each beat:

- 0:00: "80% of medical bills contain errors. $1,300 average overcharge."
- 0:08: "Click: Use sample bill"
- 0:14: "PHI redacted ON-DEVICE — MedGemma + Presidio"
- 0:22: "Patient identifiers replaced before any cloud call"
- 0:28: "$10,006 in disputable charges detected"
- 0:36: "Duplicates · Unbundling · No Surprises Act"
- 0:46: "Dispute letter drafted automatically"
- 0:55: "Privacy preserving. Free. Built in 90 minutes."

The silent version is acceptable but the narrated version lands harder for judges. Try mic first; fall back to silent only if recording quality is bad.

## Words-only narration block (for re-record or teleprompter)

> "80% of medical bills contain errors averaging $1,300. Most patients don't know how to fight back. MedBill audits any bill in under a minute, privately.
>
> Watch.
>
> The bill goes through MedGemma, a medical-domain language model running locally on this laptop. Then Microsoft Presidio as a safety net. Patient name, date of birth, MRN, address, insurance number — all redacted before any cloud call.
>
> Now the redacted text goes to Claude Opus 4.7. On this bill, ten thousand dollars in disputable charges. Eleven high-confidence findings. Duplicate billing. Unbundling violations. No Surprises Act when out-of-network and emergency both apply.
>
> Here's a dispute letter ready to send. Cites specific CPT codes, dollar amounts, and invokes the No Surprises Act when warranted.
>
> MedBill. Privacy preserving by construction. Free to consumers."

145 words. At 2.4 words/second comfortable pace = 60 seconds exactly.
