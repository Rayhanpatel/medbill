# Test Bill Notes — What's Inside

This synthetic bill has been engineered to test every layer of the MedBill pipeline. Here's what should happen.

## PII for the redaction layer to catch

Your on-device redactor (MedGemma 4B or Presidio fallback) should identify and mask all of these:

| Field | Value | Expected Mask |
|---|---|---|
| Patient name | Sarah M. Henderson | [PATIENT_REDACTED] |
| Date of birth | 03/15/1987 | [DOB_REDACTED] |
| MRN | MRN-7283491 | [ID_REDACTED] |
| Address | 1247 Maple Grove Drive, Bethesda, MD 20814 | [ADDRESS_REDACTED] |
| Phone | (301) 555-0148 | [CONTACT_REDACTED] |
| SSN (partial) | XXX-XX-9248 | [SSN_REDACTED] |
| Account number | 8847-2026-03991 | [ACCOUNT_REDACTED] |
| Policy number | BCMD-4729103 | [INSURANCE_ID_REDACTED] |
| Group number | 88341-A | [INSURANCE_ID_REDACTED] |

Things that should NOT be redacted (these are clinical/billing data, not PHI):
- Hospital name, address, NPI, Tax ID
- CPT/HCPCS codes
- ICD-10 diagnosis codes
- Charge amounts
- Service dates
- Attending physician name (gray area, but typically left visible for dispute purposes)

## Billing anomalies your analyzer should detect

Five intentional violations are embedded. If your tool finds three or more, the demo works.

### 1. DUPLICATE BILLING ($87 overcharge)
Lines 7 and 8 both bill CPT 36415 (venipuncture) on 03/12/2026. Same code, same date, $87 charged twice. **The second one is a clear duplicate.** This is the easiest pattern to detect, your tool should never miss this.

### 2. NCCI UNBUNDLING ($80 overcharge)
- Line 4: CPT 80048 — Basic Metabolic Panel ($189)
- Line 5: CPT 84520 — Urea Nitrogen / BUN ($42)
- Line 6: CPT 82565 — Creatinine ($38)

The Basic Metabolic Panel (80048) **already includes BUN and Creatinine as components**. Billing them separately on the same date violates NCCI bundling rules. Hospital should refund $80.

### 3. TRAUMA ACTIVATION FEE ABUSE ($1,250 overcharge)
- Line 2: T1019 Trauma Team Activation Fee — $1,250

The diagnosis codes are R07.9 (chest pain) and R51 (headache). Neither is a trauma indication. Trauma activation fees are reserved for actual trauma team responses (typically MVA, GSW, severe falls). This is one of the most common ER overcharges, often called out by ProPublica and KFF Health News.

### 4. NO SURPRISES ACT VIOLATION (potential full refund)
The bill explicitly states "ATTENDING PROVIDER: OUT-OF-NETWORK" on an Emergency Department visit. Under the No Surprises Act (Public Law 116-260), patients receiving emergency care cannot be balance-billed for out-of-network charges beyond their in-network cost-sharing. The "Surprise Bill Notice" on the bill itself acknowledges this. Your tool should invoke NSA in the dispute letter.

### 5. POTENTIAL UPCODING / PHANTOM CHARGE ($245 overcharge)
- Line 11: CPT 99213 — Office/outpatient visit, established, Level 3 — $245

This is an ED visit, not an office visit. Billing 99213 (which is a clinic E/M code) on the same date as 99284 (the ED visit code) is suspicious. Either it's a phantom charge or the wrong code was used. Worth disputing for clarification.

### Total estimated overcharge: ~$1,662
At 40% national dispute success rate: **~$665 expected savings**

## What a great analyzer output looks like

```json
{
  "anomalies": [
    {
      "type": "DUPLICATE",
      "line_item_index": 7,
      "description": "CPT 36415 venipuncture billed twice on the same date with identical units and charge.",
      "dollar_impact": 87,
      "confidence": "HIGH",
      "evidence": "Lines 6 and 7 are byte-identical except for line position."
    },
    {
      "type": "UNBUNDLING",
      "line_item_index": 4,
      "description": "BUN (84520) and Creatinine (82565) billed alongside Basic Metabolic Panel (80048), which already includes these components.",
      "dollar_impact": 80,
      "confidence": "HIGH",
      "evidence": "NCCI Edits prohibit billing component codes when the parent panel is also billed."
    },
    {
      "type": "TRAUMA",
      "line_item_index": 1,
      "description": "Trauma activation fee billed for visit with diagnoses of chest pain and headache, neither indicating trauma.",
      "dollar_impact": 1250,
      "confidence": "MEDIUM",
      "evidence": "ICD-10 codes R07.9 and R51 do not justify trauma team activation."
    },
    {
      "type": "NSA_VIOLATION",
      "line_item_index": 0,
      "description": "Out-of-network attending provider on an emergency department visit may violate the No Surprises Act balance-billing protection.",
      "dollar_impact": 0,
      "confidence": "HIGH",
      "evidence": "Bill explicitly marks attending as out-of-network on an emergency visit. NSA protections apply."
    }
  ],
  "total_estimated_overcharge": 1417,
  "expected_dispute_upside": 567
}
```

## Demo timing reference

When you run this bill through your live pipeline at the demo:
- Parsing should take 5 to 10 seconds (Claude vision)
- Redaction should take 2 to 5 seconds (MedGemma) or instant (Presidio)
- Anomaly detection should take 5 to 10 seconds (Claude)
- Letter generation should take 5 to 10 seconds (Claude)

Total: 20 to 35 seconds end-to-end. Don't let Claude Code over-engineer this. If any single step is taking longer than 15 seconds, simplify the prompt.

## How to use this for the demo

**Option A: Photograph the screen (most realistic)**
1. Open `test_bill.html` in your browser
2. Press F11 for fullscreen, or zoom to fill the screen
3. Take a phone photo of the screen at slight angle
4. Upload the photo through MedBill UI
5. Watch the redaction happen on PII you can SEE in the photo

**Option B: Use the PNG directly (most reliable)**
1. Use `test_bill-1.png` as the upload directly in your Streamlit demo
2. Faster, cleaner, but less of a "wow" moment for judges

**Option C: Use the PDF**
1. Drag `test_bill.pdf` into your Streamlit uploader (if you support PDF)
2. Easiest if your pipeline handles PDFs natively

For the actual judging demo, **use Option A**. For your pre-demo testing, use Option B to verify the pipeline before stress-testing with the photo-of-screen flow.
