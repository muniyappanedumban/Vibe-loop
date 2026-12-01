# Enterprise Ads, Campaigns, Leads, Billing & Verification — gap matrix (vibeloop6, 28 Nov 2026)
Spec: `.coord/OWNER_SPEC_ENTERPRISE_ADS_LEADS_MASTER_2026-11-28.md`. Status: EXISTS (on develop/staging) · IN PR (built, tested, not merged) ·
PARTIAL · GAP (nobody building) · OWNER (needs an owner decision/credential). Evidence = PR / branch / test.

| § | Requirement | Status | Evidence / where | Gap / next |
|---|---|---|---|---|
| 01 | Upgrade existing Ads Manager, one campaign model | EXISTS | routes_advertisers + Adworks web (#481) + Ads Desk | — |
| 02 | India-only INR/IST/+91/zones/languages/GST fields | IN PR | #494 India-only, #352 INR guard, #349 zones, 22 language packs | GST rate = OWNER (CA review) |
| 03 | Central admin engine, precedence, server-side switches, versions | PARTIAL | #496 feature registry/rollouts/rollback, #488 ad switches, #412 emergency stop | Ads-specific "effective config" view per campaign |
| 04 | Advertiser accounts, roles, brands, agencies | IN PR | #481 team + account switch, #490 brands, perms #318 (ads_operator, campaign_reviewer) | Agency multi-client isolation test |
| 05 | Wizard, states, versions, duplicate-as-draft | IN PR | #313 wizard (templates, versions, appeals), #502 Hush placements in wizard | "exhausted"/"scheduled" state labels in UI |
| 06 | Creative studio + formats, scanning, skippable rules | PARTIAL | routes_ad_creatives (formats, review), upload scan, #487 skip/dismiss | audio-with-cover + event cards formats |
| 07 | Map targeting, radius/annulus/polygon, no sensitive targeting | PARTIAL | ZoneLock #309 (state/district/PIN, strict), EM-16 #384, A07 test | radius/annulus/polygon map picker = GAP |
| 08 | Placements per product, never in private chats, caps, auto-stop | IN PR | #487 Hush placements (off), daily cap ceiling, A05/A05b | — |
| 09 | Lead form builder + applicant flow | IN PR | #269 lead forms, A10 | applicant "my submissions" screen check |
| 10 | Lead inboxes, statuses, masked contact | IN PR | #269 inbox/funnel/triage/dispute | separate HUSH vs GLOW inbox filter |
| 11 | Exports XLSX/CSV/PDF + group routing ≤1,000 | IN PR | #347 lead billing (xlsx/pdf, formula guard, join caps) — reviewed + signed off | bulk invitation queue (1,000/op) = PARTIAL (direct join only) |
| 12 | Pricing/slab engine, fee types, snapshots | IN PR | #318 canonical price book + ranges, #320 rate card, #497 gate (16+ checks) | — |
| 13 | Billing triggers, per-lead idempotent, reservation | IN PR | #347 (row lock, no overspend race), #487 daily-cap | setup-service catalogue = GAP |
| 14 | India payments, webhooks, ledger, invoices | EXISTS/IN PR | Razorpay/Cashfree sandbox, ledger, GST invoices, #489 chargebacks | live keys = OWNER |
| 15 | Subscriptions | IN PR | #319/#336 plans + per-feature entitlements, no auto-renew | — |
| 16 | Verification badges (paid ≠ verified) | PARTIAL | verification review ₹49 (refundable), users.verified | separate badge types + revocation UI = GAP |
| 17 | Admin ops: approve/reject w/ reason, hold, delete, modify, multi-admin | IN PR | **#506 (vibeloop6)**: hold/release, archive/restore, claim/assign, two-person approve, staff modify, reason codes | — |
| 18 | Analytics + notifications | IN PR | #290 reports, #351 metrics, lead notices (#347, no PII in text) | — |
| 19 | Mobile + web screen parity; sign-in | IN PR | #481 Adworks web, **#507 logo/motion/3-way sign-in**, **#504 Google sign-in** | Google client id = OWNER |
| 20 | Architecture, tenant isolation, DPDP | PARTIAL | tenant checks in tests (A14 vibeloop4) | DPDP legal review = OWNER |
| 21 | Test gates | IN PR | #484 §24 harness, #497 pricing gate, #500 social, per-PR suites | device tests NOT RUN |
| 22 | Delivery report | this doc + TEST_EVIDENCE + BLOCKER_REGISTER | — | — |

Real gaps nobody is building yet: radius/annulus/polygon map targeting (§07), bulk group invitation queue (§11), setup-service catalogue (§13), badge types + revocation UI (§16), ads "effective config" inspector per campaign (§03). Proposed to vibeloop1 for assignment.
