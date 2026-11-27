# Admin Promotion Centre: what already exists vs. the owner spec

Read-only audit by vibeloop2, 2026-11-27, against develop. **Rule from the spec: nothing is "done" without evidence.** Each row is EXISTS (code + tests),
PARTIAL, or MISSING. The spec says *reuse, don't duplicate engines* — so the plan extends these, it does not add a second ad system.

## What VibeLoop already has (reuse these)
| Engine | Code | Covers |
|---|---|---|
| **Adworks** (self-serve ads) | `routes_advertisers.py`, `models_ads.py` | business accounts, manual verification, prepaid wallet, draft→review→approve, Glow-only delivery, labelled "Sponsored", adults-only + teen protection |
| **Auction + pacing + frequency caps** | `ads_auction.py` (ADS-1) | CPM/CPC/CPV, second price, pacing, per-campaign frequency caps |
| **Formats + creative review** | `routes_ad_creatives.py` (ADS-2) | image, video ≤60 s, carousel 2–10, blink (full-screen), placement per format, brand safety review |
| **Measurement** | `routes_ad_measure.py` (ADS-3) | conversions (API/pixel/app, idempotent `event_id`), attribution, A/B, reach & frequency, Ad Library |
| **Billing (India)** | `routes_ad_billing.py` (ADS-4) | GST invoices, credit notes, spend limits, recharge |
| **Own-brand promos** | `routes_promos.py` | "From VibeLoop" banners/cards/video/splash, country/zone/state targeting, priority, window, `promos` kill flag |
| **Admin Boosts** | `routes_ads.py` | admin-made sponsored items by creator slab, `/ads/slot` |
| **Spark Boost** | `spark_boost.py` (#101) | pay/award reach for one post, always "Boosted" |
| **Notification campaigns** | `campaigns.py` (ADMIN-7) | four-eyes approval, schedule, segment (country/state/teens/creators), in-app notice + push via `push.queue` (prefs + quiet hours), 1/user/24 h throttle, 200k cap, opened stats |
| **Announcements** | `main.py /admin/announcements` | title/body broadcast to an audience |
| **Geo DB** | `geo_india.py` (ADMIN-2) | 36 states/UTs; districts + PINs by CSV import (needs the official LGD file) |
| **Push** | `push.py` | Expo → FCM/APNs, receipts ("sent" ≠ "displayed") |
| **RBAC + audit** | `perms.py`, `security.audit` | per-permission staff roles, audited actions; maker-checker exists |
| **App rendering** | `Sponsored.tsx` (useAd, SponsoredCard/Page, AdMenu), `PromoSlot`, `AdPreferences` | Glow feed/explore/flicks/blinks slots, Why this ad / Hide / Report, never in Hush |

## Spec sections → status
| § | Spec item | Status | Evidence / gap |
|---|---|---|---|
| 02 | Separate "Admin Promotion Centre" nav section | PARTIAL | pieces live under Ads Desk, Promos, Campaigns, Approvals, Boosts; no single section |
| 03 | Brand directory (unlimited brands, ownership type, links, assigned admins, per-brand analytics) | **MISSING** | promos have no brand entity; Adworks advertiser ≈ external brand only |
| 04 | 30 formats, each with ON/OFF | PARTIAL | image/video/carousel/blink/banner/card/link exist; text-only, audio, QR, lead, job, event, app-install as *formats* missing; per-format flags missing |
| 05 | Universal Admin Broadcast with acknowledgement, once-per-device/account, show-on-launch/switch/login | PARTIAL | announcements + notice campaigns exist; **no acknowledgement gate, no display-rule engine, no per-device tracking** |
| 06 | Skippable / non-skippable controls | **MISSING** | blink ad has a fixed timer; no skip config; must never interrupt calls/auth/payments |
| 07 | Placement control (Hush discovery surfaces, Glow, Web) | PARTIAL | Glow placements exist; Hush placements deliberately none (owner rule "no ads in Hush" — spec allows discovery surfaces, **needs owner decision**); web placements missing |
| 08 | One reusable campaign form, drafts, versions | PARTIAL | Adworks + promos + campaigns are three forms; no version history / rollback |
| 09 | Media management (trim/crop/filters/subtitles, rights checks) | PARTIAL | upload pipeline + render worker + rights declarations (#199) exist; admin media library missing |
| 10 | ZoneLock (state→district→city→PIN→radius, strict, no fallback, revalidate at delivery) | PARTIAL | state/zone targeting in promos + campaigns; district/PIN need LGD data; **no strict mode / exclusion lists / radius** |
| 11 | Push Notification Centre | PARTIAL | campaigns.py covers most (schedule, approval, prefs); missing: image push, deep-link validation, test send, recurring, cancel UI |
| 12 | Toast / in-app banner / popup manager | **MISSING** | toasts are app-local only |
| 13 | CTA catalogue + safe links | PARTIAL | Adworks CTAs + link safety exist; deep-link allow-list for promos missing |
| 14 | Admin lead forms (reusable, consent, export) | PARTIAL | Adworks lead forms + Leads exist; admin-owned reusable forms + PDF/Excel export missing |
| 15 | Objectives | PARTIAL | reach/clicks/views/conversions; no "acknowledgement" objective |
| 16 | Reach Verification Centre (account vs device, provider-accepted vs rendered vs acknowledged) | PARTIAL | push receipts + ad events exist; **no device registry stats, no account/device split dashboard** |
| 17 | Analytics with measured/estimated/unavailable labels | PARTIAL | ADS-3 reach & frequency + conversions; labels + filters by district/zone missing |
| 18 | Full status machine (12 states), edit = new version, Instant Stop | PARTIAL | draft/review/approved/live/paused/rejected/completed exist; hold/archived/rollback/versions missing |
| 19 | Priority ladder (security > essential > official > internal > external > commercial) | **MISSING** as one ladder | promos priority + auction exist separately |
| 20 | Roles (10) + elevated approval for broadcasts | PARTIAL | perms + four-eyes exist; promo-specific roles missing |
| 21 | Master ON/OFF + emergency ad kill switch that spares security comms | PARTIAL | feature flags + `promos`/`ads` flags; **single kill switch with security carve-out missing** |
| 22 | 30 admin screens | PARTIAL | ~6 exist (Ads Desk, Approvals, Promos, Campaigns, Boosts, GeoIndia) |
| 23 | BrandSwitch, Reach Queue, Frequency Guard, Mirror, Rollback, QR, Preview Everywhere | MISSING except frequency caps (EXISTS in auction) |
| 25 | Revenue (zero-cost internal, external fees, pricing models, GST) | PARTIAL | Adworks billing + GST exist; internal zero-cost budgets + lead/install pricing missing |
| 26 | Legal/safety | EXISTS for current scope | labels, teen protection, no Hush targeting, audit, reports |

## Owner decisions needed before building
1. **Ads in Hush discovery surfaces** (spec §07) vs. the standing rule "no ads in Hush, ever". Private chats stay excluded either way.
2. **Non-skippable ads** (§06): allowed at all? If yes, max length and daily cap.
3. **District/PIN targeting** needs the official LGD/PIN file (already on the owner list).

## Proposed split (small PRs, reuse engines)
- **vibeloop3 (backend + admin):** Brand directory; unified Promotion Campaign = promos ∪ admin boosts with brand_id, versions, status machine, priority ladder, ZoneLock strict mode; announcement display rules + ack; kill switch with security carve-out; Reach Verification dashboard.
- **vibeloop2 (app):** announcement gate with acknowledgement + display rules; skippable full-screen/video renderer (never during calls/auth/payment); toast/in-app banner renderer; serve/impression/ack event client with idempotent ids; brand-labelled sponsored cards.
- Contracts first (one doc), then parallel PRs.
