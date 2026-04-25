# Sample bills

Synthetic fixtures for the MedBill demo. No real patient data.

## `bill_1.txt`

Hand-crafted ER bill with planted anomalies. The combination is designed to produce at least two HIGH-confidence findings on every run:

| Anomaly type | Trigger in the bill |
|---|---|
| `DUPLICATE` | CPT 80048 billed on lines 4 and 5, same date of service |
| `UNBUNDLING` | 80048 billed alongside 80053, which already includes 80048 |
| `UPCODE` | 99215 (highest-complexity E/M) paired with J06.9 (trivial URI) |
| `NSA_VIOLATION` | ED visit (99285) marked OUT-OF-NETWORK |
| `EXCESSIVE_MARKUP` | Multiple lines charge > 3x Medicare rate (e.g., 93000 at $340 vs ~$17 reference) |

The fake patient block (name, DOB, MRN, account, address, phone) triggers Presidio's redactor so the on-device redaction step has visible output.

## `bill_1.png` (generated)

Role 3 renders `bill_1.txt` to PNG so judges who want to see image upload can drop it into a future image-enabled path. Not required for the core demo.
