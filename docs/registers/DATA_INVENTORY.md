# Personal-data inventory (generated)

`backend/.venv/bin/python scripts/gen_data_inventory.py` — EM-20-021. Rules-based classification for the DPO's minimisation review; full rows in DATA_INVENTORY.csv.

- Tables: 253 · personal-looking columns: 1563 · high sensitivity: 23
- High-sensitivity columns KEPT after erasure (legal reason in PURGE_KEEP): 12
- High-sensitivity columns in tables with NO user link (check how they're found and deleted): 0
- Columns flagged for minimisation review: 119
- Retention needing the owner's legal confirmation: creator_kyc

## By category

| Category | High | Medium | Low |
|---|---|---|---|
| behaviour | 0 | 0 | 40 |
| contact | 0 | 10 | 0 |
| content | 0 | 119 | 0 |
| credential | 15 | 0 | 0 |
| device | 0 | 12 | 0 |
| financial | 0 | 39 | 0 |
| government_id | 4 | 0 | 0 |
| identity | 0 | 0 | 60 |
| location | 4 | 0 | 0 |
| other | 0 | 0 | 832 |
| safety | 0 | 6 | 0 |
| system | 0 | 0 | 422 |

## High-sensitivity data kept after account erasure

- `ad_billing.gstin` (government_id) — kept by design: business billing identity (GSTIN) — tax law
- `ad_invoices.buyer_gstin` (government_id) — kept by design: tax invoices — tax law
- `approval_tokens.payload_hash` (credential) — kept: security audit of signed approvals
- `consent_records.ip_hash` (credential) — kept by design: proof of consent (DPDP s6) — kept; holds a short IP hash and user agent only
- `creator_kyc.pan_enc` (credential) — kept by design: LEGAL-CONFIRM: payout KYC (PAN, bank, UPI — encrypted) kept for the KYC/PMLA retention period after the last payout
- `creator_kyc.bank_enc` (credential) — kept by design: LEGAL-CONFIRM: payout KYC (PAN, bank, UPI — encrypted) kept for the KYC/PMLA retention period after the last payout
- `creator_kyc.vpa_enc` (credential) — kept by design: LEGAL-CONFIRM: payout KYC (PAN, bank, UPI — encrypted) kept for the KYC/PMLA retention period after the last payout
- `payouts.token_id` (credential) — kept: money record
- `posts.lat` (location) — kept: hidden + detached above (others' comments/reactions point at them)
- `posts.lng` (location) — kept: hidden + detached above (others' comments/reactions point at them)
- `publishes.token_id` (credential) — kept by design: one-time publish token ids, not personal
- `tax_snapshots.buyer_gstin` (government_id) — kept by design: GST snapshots — tax law
