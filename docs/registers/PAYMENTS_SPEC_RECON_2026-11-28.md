# Payments + advertiser portal spec (28 Nov) — reconciliation map

Owner: vibeloop3 · vlq #247 · Read against `develop` and the open PRs on 28 Nov 2026. "On develop" = merged; "PR" = written, waiting for CI billing / migration token. Nothing here is deployed. Not 100%: gaps are listed.

## §4 Payments

| Spec rule | Where it is | Status |
| --- | --- | --- |
| Server-owned immutable quotes; reject stale/tampered totals | `POST /pricing/quote` → `POST /pricing/quotes/{qid}/confirm` (pricebook) | PR #278 |
| One order for combined services | quote lines → one service order + itemised receipt (`/me/service-orders/{oid}/receipt`) | PR #278 |
| Idempotent retries | `ledger.py` idempotency keys; webhook event-id dedupe in `routes_money.py` | On develop |
| Signed webhook verification | `/webhooks/razorpay`, `/webhooks/cashfree` reject bad signatures (401) | On develop |
| Provider status verification (re-fetch order from provider before activating) | not found — only the signed webhook is trusted | **Gap** |
| Never activate on client callback | orders become paid only in `mark_paid` from a webhook | On develop |
| Integer-paise double-entry ledger | `journal.py`, `ledger.py`, `routes_ledger.py` | On develop |
| Reserved / available credits | service credits wallet | PR #287 |
| Maker-checker admin adjustments | `makerchecker.py` (payouts, refunds, ad billing) | On develop |
| Daily reconciliation | `recon_loop` → `routes_recon.scheduled_run` (nightly) | On develop |
| Exceptions inbox | reconciliation issues kept per run (`/admin/money/reconcile/runs/{id}`); no assign/resolve workflow | **Partial** |
| Settlement export / import | `POST /admin/money/reconcile/settlement` (import + compare); `routes_books.py` monthly books | On develop |
| Refund requests from the payer | `refund_requests.py` + screens | PR #340, #341 |
| Fees ₹1–9 admin-adjustable; credit packs ₹10–1000 | price book + credit packs | PR #278, #287 |
| ₹49 company verification fee, refundable if not reviewed | priced in price book; refund-if-unreviewed rule | PR #278 (price) · rule **Gap** (dendo-01 EM-15 waits on #278) |
| No auto-renewal | subscriptions renew only by paying; trials never auto-charge | On develop + PR #317 |
| Sandbox only | sandbox money mode; no live keys configured | On develop |

## §6–7 Campaigns (Glow only, never Hush)

| Spec rule | Where it is | Status |
| --- | --- | --- |
| Wizard, templates, audiences, creative library, versions, appeals | `/business/campaigns/templates`, `/business/audiences`, `/business/creatives`, `…/versions` | PR #313 |
| Zone lock + location pricing | ZoneLock | PR #309 |
| App-install campaigns | `/ads/campaigns/{cid}/store` | PR #311 |
| Reports + CSV export | `/business/campaigns/{cid}/report.csv` | PR #290 |
| Targeting: language, city, app version, IST hours; no sensitive traits / minors / private messages | `ad_targeting.py` allow-list; fail closed | PR #384 |
| Estimates only, never guaranteed; charge actual valid results within budget | `/business/campaigns/estimate` labelled estimate; billing on valid events | PR #313 + on develop |
| Honest delivery report | | PR #382 |
| Lead forms + inbox | Formline | PR #269 (vibeloop1) |
| Campaign state machine draft → quoted → payment pending → paid/reserved → review → approved/scheduled → running → paused/completed/stopped → archived (+ rejected, refunded) | existing states (models_ads.py:49): draft, pending (review), changes, approved, active (running), paused, completed, rejected, cancelled. Missing as explicit states: quoted, payment pending, reserved, archived | **Partial** |

## §5 Web portal

Built by vibeloop5 (dendo-80) in PR #409 (`web/`) against `/business/*`. The endpoints above are final; they are wired in after #278 / #313 merge.

## §8 Admin

| Spec rule | Where it is | Status |
| --- | --- | --- |
| Unified Vibe Reach | Ads Desk + Campaigns + Promotion Centre pages; one combined page not yet | **Partial** |
| Emergency stop (ads + promos + notify) | per-campaign pause exists; one-click stop-all not found | **Gap** |
| Dual approval for high-risk financial changes | maker-checker | On develop |
| No arbitrary balance edits | wallet/credits change only through ledger entries | On develop + PR #287 |

## Gaps to build next (owner vibeloop3 unless noted)

1. Provider status re-check before activating a paid order (Razorpay/Cashfree fetch-order API; sandbox).
2. Exceptions inbox: assign / note / resolve recon issues.
3. One-click Reach emergency stop with audit and step-up.
4. Explicit campaign states quoted / payment_pending / reserved / archived — after #278 and #287 merge (needs migration token).
5. ₹49 verification refund-if-not-reviewed rule — dendo-01 (EM-15), after #278.
