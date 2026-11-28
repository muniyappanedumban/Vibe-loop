# Vibe Reach advertising spec (28 Nov) — vibeloop3 lane reconciliation (§07 §13 §14 §16 §17)

vlq #301 · checked against develop + the open ads/money stack on 28 Nov 2026. Labels: VERIFIED (on develop, tested) · IN PR · PARTIAL · MISSING · BLOCKED.
Acceptance tests A04 / A05 / A08 / A09: `backend/tests/test_reach_acceptance.py` (real requests, real Postgres row locks, sandbox money).

| § | Requirement | Label | Where / evidence |
| --- | --- | --- | --- |
| 07 | Objectives reach · engagement · profile visits · clicks | VERIFIED | models_ads.Campaign.objective, routes_advertisers |
| 07 | App-install objective | IN PR | #311 |
| 07 | Lead objective (OneForm) | IN PR | #269 (vibeloop1) |
| 07 | Wizard objectives / templates / audiences | IN PR | #313 |
| 07 | Billable units CPM / CPC / CPV; only measurable units charged ("complete" never charged) | VERIFIED | ads_auction BID_TYPES; ad_event charges only the sealed token's unit |
| 13 | Server-owned quote, confirm, receipts (services) | IN PR | #278 price book |
| 13 | Ad wallet top-up → verified webhook only | VERIFIED | routes_advertisers topup + routes_money webhooks |
| 13 | Provider re-check before activating a paid order | IN PR | #417 |
| 13 | Spend = ledger: wallet debit + revenue booking per counted event, idempotent | VERIFIED + A04 | wallet_add idem `spend:<event>`, book_revenue; A04 asserts campaign.spent = Σ event cost = Σ wallet spend |
| 13 | Monthly spend limit / credit line | VERIFIED | routes_ad_billing (BILL.can_spend) |
| 13 | Reconciliation + exceptions inbox | VERIFIED + IN PR | routes_recon; #413 |
| 14 | Lifecycle draft → pending → approved → active → paused → completed / rejected / cancelled | VERIFIED | models_ads.py:49 |
| 14 | Lifecycle states quoted / payment_pending / reserved / archived | MISSING → BLOCKED | needs #278 + #287 merged and the migration token |
| 14 | Delivery order: eligibility (teen, 18+, country, placement, ZoneLock, targeting) → auction → winner token | VERIFIED + IN PR | campaign_for_slot / eligible(); ZoneLock #309, targeting #384 |
| 14 | Pacing: daily cap | **FIXED here** | events now clamp to the daily cap under the campaign row lock; before, tokens issued earlier could overspend (A04 showed ₹3.60 spent on a ₹0.50 cap) |
| 14 | Budget never exceeded under concurrency | VERIFIED + A04 | row locks on campaign + advertiser; A04: 12 concurrent events on ₹1 → exactly ₹1 |
| 14 | Frequency: per user per day, per session, per campaign bid cap | VERIFIED | maxPerUserDay, maxPerSession, freqCapPerDay |
| 14 | No fake fill | VERIFIED + A05/A08 | slot returns ad: null when nothing eligible; house ads only when an admin set them, labelled |
| 14 | Pause / resume / stop / kill switch | VERIFIED + A08 | paused → not served and events 404 (never charged); Promotion Centre kill → no ads; one-press Reach stop IN PR #412 |
| 16 | Served ≠ impression (impression only with a sealed delivery token from the app) | VERIFIED + A09 | ad_event requires AU.unseal token |
| 16 | Dedupe: impression once per user/hour, click/view/complete once per day | VERIFIED + A09 | AdEvent.dedupe unique |
| 16 | Invalid traffic recorded (no token, expired, other user's token, no impression, duplicate, session cap, inactive) | VERIFIED + A09 | campaign_reports.record_invalid; reports show invalid counts (#290) |
| 16 | N/A on zero denominator (CTR etc.) | VERIFIED | ctr null when 0 impressions; reports return None |
| 16 | Reach (unique people) | IN PR | #290 reports, creator reach #351 |
| 16 | Skip / dismiss | IN PR · PARTIAL | skip event: vibeloop5 PR on #313; "Hide this ad" saved server-side (#273) — not yet a report metric |
| 17 | Admin control matrix generated from code | IN PR | vibeloop5 #419 |
| 17 | Hush hard-deny, even for admin flags / slabs / policy | VERIFIED + A05 | chat_list → null; Hush places → 422; policy with chat_list → 400; campaign placements Literal excludes Hush |
| 17 | Staff permissions on every admin ads route | VERIFIED | perms MOD/FIN; test_admin_authz |
| 17 | Emergency stop across ads + promos + campaign sends | IN PR | #412 |

## Next (vibeloop3)
1. Dismiss as a report metric (reuse #273's server "hide" record) — after #313 merges.
2. Lifecycle states quoted / payment_pending / reserved / archived — when the migration token reaches vibeloop3.
