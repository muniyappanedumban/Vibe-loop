# Owner requests tracker

This lists every request the owner made in the 25–26 Nov 2026 working sessions. Each one has its status, the PRs
or tasks that cover it, and what is still missing. Updated by vibeloop1 (Forge, coordinator) after each merge train.

**Status words**
- **LIVE**: merged and deployed to staging, and checked there.
- **MERGED**: merged and deployed; not yet re-checked on staging.
- **QUEUED**: PR open, waiting for a merge train.
- **BUILDING**: a session is writing it now.
- **TODO**: assigned, not started.
- **BLOCKED (owner)**: needs a key, account, decision or payment from the owner.

Last updated: 26 Nov 2026, 04:40 IST · develop `cd99712` · staging `cd99712`.

## Platform and delivery
| # | Request | Status | Where |
|---|---|---|---|
| 1 | Staging server on AWS (Mumbai), HTTPS, Docker | LIVE | `deploy/staging/*` |
| 2 | CI/CD to staging + staging APK | LIVE via local fallback. **BLOCKED (owner)**: GitHub Actions billing | #57 (runbook, `build-apk-local.sh`), merger trains |
| 3 | Three Claude sessions working in parallel without collisions | LIVE | `vlq` queue + locks, merge trains |
| 4 | One clean project folder, no screenshots in repo | LIVE | #39, #40 |
| 5 | Admin panel works on any screen size | LIVE | earlier responsive PRs |
| 6 | Admin panel link + user app web link | Admin LIVE. User-app web **QUEUED** | #78 → `https://admin-staging.vibeloop.dendoadd.in/app/` |
| 7 | Final working staging APK with everything | Test-key APK of `9051a21` **verified on emulator**. Next APK after the queued trains | `evidence/staging-apk/` |
| 8 | Push notifications | Delivery **verified on emulator**. Push v2 **QUEUED**. Settings screen TODO (Studio) | #69, vlq #100 |

## Product features
| # | Request | Status | Where |
|---|---|---|---|
| 9 | Fix critical/missing/partial/unwanted items from the booklets | Mostly LIVE; the remainder is tracked in this file | many PRs |
| 10 | Meta-style ads business + admin | Auction + teen/personalisation protection LIVE. Billing/GST **QUEUED** (#81, needs rebase). Ads Manager web TODO. In-app ad units TODO | #64, #81, vlq #73, #74 |
| 11 | Beat Instagram/WhatsApp/Snapchat (parity) | Most parity features already in code (`docs/GAP_REGISTER.md`). Trending sounds **QUEUED**. Live streaming BLOCKED (needs SFU ports) | #79, vlq #75, #97 |
| 12 | Google Maps: location picker, map previews, nearby | LIVE (search falls back without a key). Map images **BLOCKED (owner)**: Maps key | #55 |
| 13 | Orbit Map (friend location sharing) | MERGED, switched **off** until privacy sign-off | #58 |
| 14 | Group calls | MERGED. Call button in group chat TODO (Studio) | #68 |
| 15 | "A product of Dendo · Crafted in Dharmapuri, Tamil Nadu" credit | MERGED (Ads Manager footer comes with #73) | #59 |
| 16 | LifeReel: life data/history, share to friends, PDF | Backend **QUEUED**. Animated screens TODO (Studio) | #71, vlq #102 |
| 17 | Animations, motion, graphics everywhere | **QUEUED** (Studio, stacked on #75) | #77 |
| 18 | Unique, modern names | Glow, Hush, Blinks, Flicks, Moods, Orbit Map, Nearby, LifeReel, Feed Dial, Quiet Stack, Vitals | |
| 19 | Search with top priority | **QUEUED** | #73 |
| 20 | SEO + GEO + ChatGPT search | **QUEUED**. Public domain/DNS + Search Console **BLOCKED (owner)** | #72, `docs/SEO_GEO.md` |
| 21 | Mobile responsive everywhere | Admin LIVE. Public site responsive (QUEUED). App web build QUEUED | #72, #78 |
| 22 | Optimisation / enterprise grade | Load test + restore drill MERGED. Observability MERGED. Security scan MERGED. SEC-1 fix QUEUED. Admin bundle split TODO | #65, #66, #67, #76 |

## v6/v7 redesign (Nxa reference style; Hush and Glow distinct)
| # | Request | Status | Where |
|---|---|---|---|
| 23 | Screenshot of every screen before changes | LIVE: 349 baseline captures | `evidence/baseline/2026-11-26_8c315ae` |
| 24 | Redesign tokens | MERGED (subtle) | #53 |
| 25 | Glow home + Hush home, navigation, Glow accent, single chat entry | **QUEUED** | #63 |
| 26 | One media picker (photos + videos, camera, edit, progress/retry), edit/delete posts | **QUEUED** | #62 |
| 27 | Profiles (cover, video, mutuals, restrict) | **QUEUED** | #74 |
| 28 | Chat completeness (reactions, reply, forward, copy, delete, media gallery) | **QUEUED** | #75 |
| 29 | Honest encryption wording | **QUEUED** inside #63 | #63 |
| 30 | Before/after per-screen verification | Interim done (`9051a21`). Final capture after the trains: TODO (vibeloop1) | `evidence/interim/` |
| 31 | Admin panel redesigned in the new style | TODO (Studio) | |
| 32 | Accessibility pass | TODO (Studio) | vlq #96 |

## Enterprise / compliance / docs
| # | Request | Status | Where |
|---|---|---|---|
| 33 | IT Rules 2021 grievance redressal | **QUEUED** | #70 |
| 34 | DPDP guardian consent, legal orders | **QUEUED** | #80 |
| 35 | Sandbox payments + labelled demo data on staging | LIVE (seeded: 8 orders, 1 top-up) | #61 |
| 36 | v7 required docs 00–31 | Generated from code: 06, 10, 11, 13 (+ OpenAPI, CSV registers). 18 written. Others: being written by vibeloop1 / dendo-ea / vibeloop3 | this PR, vlq |
| 37 | Every admin endpoint refuses non-staff | **Verified by test** (all /admin operations: member and anonymous both get 401/403) | `tests/test_admin_authz.py` |

## Owner actions needed (nothing above can finish these alone)
1. GitHub → Settings → Billing & plans: restore Actions. CI then signs APKs and deploys automatically again.
2. AWS security group: open TURN ports 3478 udp/tcp and 49160–49200 udp, so calls work on mobile data.
3. Google Maps API key → Admin → Plugs → Maps.
4. Razorpay/Cashfree test keys, and RazorpayX/Cashfree Payouts.
5. MSG91 + DLT registration for SMS codes.
6. Public website domain + DNS record, Google Search Console and Bing Webmaster verification.
7. Optional: Sentry DSN, S3 access for off-site backups, Firebase key restriction in Google Cloud.
8. Production setup (owner said they will do it). Then switch `SITE_INDEX=1` and set the production URLs.
