# India pricing correctness audit (vlq #323, QA lane vibeloop6) — 28 Nov 2026
Spec: `.coord/OWNER_SPEC_INDIA_PRICING_PAYMENTS_2026-11-28.md`. Approved live amounts only: service fees ₹1–₹9, credit packs ₹10–₹1,000,
company review ₹49 (refundable). Everything else = disabled sandbox SKU. One price table. No Hush ad SKU, candidate fee ₹0, no auto-renewal.
Method: (1) `backend/tests/test_pricing_policy.py` run against the #278 price book; (2) a scan of every open PR's added lines
(203 PRs) plus develop for price tables / hard-coded amounts (`₹n`, `PRICES =`, `price: n`, `fee*: n`, `amount: nnn`, `rupees * 100`).

## Findings
| ID | Sev | Where | Finding | Required fix | Owner | Status |
|---|---|---|---|---|---|---|
| P-01 | HIGH | #278 `price_book.SEED` (+ every PR stacked on it: #287 #303 #315 #321 #331 #365 #493) | 39 SKUs seeded **active** above the approved ranges: install targets ₹19–₹9,999, company job posts ₹19/₹29/₹49, company meetings ₹19/₹49, lead packs ₹19–₹3,499 (`test_only_approved_prices_are_active` lists all). `ensure()` seeds every line `active=True`. | Seed §12/§13 and out-of-range lines with `active=False` (sandbox SKU); only ₹1–₹9 services, ₹10–₹1,000 packs and the ₹49 review active | vibeloop3 | OPEN (vibeloop3 fixing) |
| P-02 | HIGH | #278 `PUT /admin/prices/{code}` + publish | Admin can save and publish any price ₹1–₹1,00,000 as active (`PriceIn.price ge=100 le=10_000_000`); nothing enforces the approved ranges on activation | Publish (and the draft) must refuse `active=True` outside the approved range for that section; proposed amounts stay inactive | vibeloop3 | OPEN |
| P-03 | MEDIUM | develop `seed.py` Plans | "Backstage Pass ₹99/month" and "Creator Pro ₹299/month" are seeded (demo=True) and listed by `/money/plans` when money is on. §13 says Pro plans are reference-only/disabled | Seed plans inactive (or drop), move plan pricing to the price book as disabled SKUs | vibeloop2 (§3 plans) | OPEN |
| P-04 | MEDIUM | develop `routes_money.DEFAULT_SETTINGS.feePercent = 8.0`, `config_resolver fees.platformFee 0.08`, `slab:pro platformFee 0.06` | Percentage platform fees exist as hard-coded defaults; §13 percentage fees are reference-only/disabled. (Money switches default off, so not live today) | Default 0 / disabled until an approved SKU exists; one source (price book), not three | vibeloop3 + vibeloop1 | OPEN |
| P-05 | MEDIUM | develop `routes_advertisers.POLICY_DEFAULTS` (`cpmRate 15000`, `minBudget 50000`, `minTopup 50000`) | A second, hard-coded ads rate card outside the price book | Ads rate card as disabled SKUs in #278 (vibeloop1 §7 lane), policy reads from it | vibeloop1 | OPEN |
| P-06 | LOW | #385/#494/#495 `BrandEnquiry.tsx` budget bands (Under ₹10k … ₹2L+) | Display-only budget ranges for an enquiry form, not prices | none (not a price) | — | OK |
| P-07 | LOW | #450 `pro/Pro.tsx` services `pricePaise` | Professionals set their OWN service price (beneficiary = professional), not a platform SKU | Confirm with owner that §2 "service fee ₹1–₹9" is the platform's fee only | owner | QUESTION |
| P-08 | OK | develop `routes_subs.py` | Renewals are new one-off payment links the subscriber pays; no card mandate, no auto-charge | — | — | OK (no auto-renewal) |
| P-09 | OK | #278 catalogue | No Hush ad SKU; "HUSH group lead collection" (₹5) is a consented lead form, not an ad | — | — | OK |
| P-10 | OK | hiring/meetings | Candidate never pays (job text with "fee" refused; recruitment meeting with fee refused) — §24 A16 | — | — | OK |
