# 01 · Feature gap register (consolidated)

Status as of 26 Nov 2026, develop @ c8b5174. One list of the gaps that are still open, each tied to evidence and to a
vlq task where one exists (`vlq list --all`). Status words as in [00_CURRENT_STATE_AUDIT.md](00_CURRENT_STATE_AUDIT.md).

## Source registers (not copied here)

| Register | What it holds | Note |
|---|---|---|
| [GAP_REGISTER.md](GAP_REGISTER.md) | Phase 1 row-by-row audit, 230 rows (DONE 108 · PARTIAL 60 · MISSING 49 · BLOCKED 13) | Dated 17 Nov. Many rows have since shipped (e.g. audio posts PR #31, crop/rotate PR #51, Mood audience vlq #46, highlights/archive PR #16, render worker PR #14). Treat it as history; use this file for what is open |
| `PARITY_AUDIT.md` | Parity against Instagram / WhatsApp / Snapchat | Not on disk at c8b5174. It lands with GitHub PR #106 |
| [04_RISK_REGISTER.md](04_RISK_REGISTER.md) | Risks (likelihood/impact/owner) | Gaps below that are also risks cite the R-number |
| [02_PR_TASK_RECONCILIATION.md](02_PR_TASK_RECONCILIATION.md) | Every PR and its vlq branch | Open PRs not merged at c8b5174: #29, #69, #71, #73, #74, #75, #77, #79, #83, #84, #86, #87, #88, #92 (from `git log --merges`) |

## Open gaps: engineering

| # | Gap | Area | Evidence | vlq | Status |
|---|---|---|---|---|---|
| G-01 | Chat completeness: reactions, reply, forward, copy, delete-for-everyone, media gallery | Hush | vlq text; part in PR #75 (open) | #82 | PARTIAL |
| G-02 | Navigation remodel finished (dock ≤ 5, global search + notifications entry) | Both | PR #63 merged at c8b5174 (Glow/Hush home); task still open | #85 | PARTIAL |
| G-03 | Unified media picker everywhere (posts, Blinks, Moods, chat, profile) | Both | PR #62 merged (V7-MEDIA); task still open | #81 | PARTIAL |
| G-04 | Audio post player in feed + sound picker in composer | Glow | in progress | #66 | PARTIAL |
| G-05 | Profile completeness: cover, profile video, mutuals, restrict | Glow | PR #74 open | #83 | PARTIAL |
| G-06 | Onboarding v2 mobile flow | Glow | API PR #49 merged; mobile in progress | #34 | PARTIAL |
| G-07 | Multi-clip editor | Glow | `Editor` in `DEMO_ONLY_SCREENS` (`config_resolver.py`) | #49 | MISSING |
| G-08 | Live broadcasting on an SFU | Glow | `Live` in `DEMO_ONLY_SCREENS`; no SFU in staging compose | #97 | MISSING |
| G-09 | Auto captions + AR face lenses | Glow | "not ready" panels | #98 | MISSING |
| G-10 | Shopping tags on posts | Glow | in progress | #118 | PARTIAL |
| G-11 | Parity set: Snap Map polish, disappearing per chat, Communities/Channels, Close Friends, collab, Remix/Duet, Notes, multi-device + web client | Both | umbrella task; Notes bubble split out | #75, #119 | PARTIAL |
| G-12 | Hush E2EE upgrade (prekeys, double ratchet, group sender keys, encrypted media, key-change warning) | Hush | [19](19_HUSH_ENCRYPTION_THREAT_MODEL.md); R-05 | #54 | MISSING |
| G-13 | In-app ad surfaces (feed, Flicks, Blinks, Why this ad, ad prefs) | Ads | PR #88 open | #74 | MISSING on develop |
| G-14 | Web Ads Manager + admin Ad Review / Ads Revenue | Ads | — | #73 | MISSING |
| G-15 | Ad measurement (conversions, attribution, A/B, Ad Library) | Ads | PR #92 open; duplicate task | #112, #71 | PARTIAL |
| G-16 | Spark Boost | Ads | [15](15_ADS_AND_SPARK_BOOST_INTERACTION.md) | #115 | PARTIAL |
| G-17 | Admin Approvals inbox (maker-checker UI) | Money | `makerchecker.py`; PR #88 open | #80 | PARTIAL |
| G-18 | Creator KYC form + admin KYC queue + "Send via provider" | Money | backend PR #54; UI PR #87 open | #86 | PARTIAL |
| G-19 | Settlement auto-fetch (Razorpay/Cashfree) | Money | `recon_loop` exists; in progress | #121 | PARTIAL |
| G-20 | Creator Earn dashboard + business screens + MC pages for Ledger | Money | in progress | #37 | PARTIAL |
| G-21 | LifeReel screen | Glow | backend PR #71 and UI PR #86 both open | #102 | MISSING on develop |
| G-22 | App-wide motion (Reduce Motion aware) | Both | PR #77 open | #103 | MISSING on develop |
| G-23 | Maker credit everywhere (one shared MadeBy component) | Both | PR #59 merged the credit; task open for remaining places | #90 | PARTIAL |
| G-24 | Guardian consent + nominee + grievance row in mobile | Compliance | API in PR #80; R-08 | #107 | PARTIAL |
| G-25 | Accessibility pass | Compliance | [25](25_ACCESSIBILITY_LOCALIZATION.md) §2; R-13 | #96 | PARTIAL |
| G-26 | Localisation: 4 of 8 offered languages have 0 strings | Compliance | [25](25_ACCESSIBILITY_LOCALIZATION.md); R-12 | — (no task found) | PARTIAL |
| G-27 | Alert paging channel | Ops | [29](29_RELEASE_ACCEPTANCE_CHECKLIST.md) P0; R-14 | — (no task found) | MISSING |
| G-28 | Media on object storage + CDN | Ops | `MEDIA_DIR` volume; SCALING §5; R-04 | #36 referenced in docs (S3 part) | MISSING |
| G-29 | CAPTCHA / device checks for sign-up | Safety | R-17 | — (no task found) | MISSING |
| G-30 | Web account-deletion page for Play Store | Release | R-20; doc 26 §4 | — (no task found) | UNKNOWN |
| G-31 | Automated mobile E2E tests, iOS tests | Quality | [28](28_TEST_STRATEGY_AND_RESULTS.md) "Not covered yet" | — | MISSING |
| G-32 | Public landing website follow-up PR | Web | `landing/` merged via PR #99; task still open | #116 | UNKNOWN (task not closed) |

## Open gaps: blocked on the owner (external)

| # | Gap | Evidence | vlq | Status |
|---|---|---|---|---|
| B-01 | Real OTP SMS (MSG91 + DLT) | R-01; [PRODUCTION_KEYS.md](PRODUCTION_KEYS.md) §1 #5 | — | BLOCKED_EXTERNAL |
| B-02 | Calls on mobile data: AWS TURN ports (UDP/TCP 3478, UDP 49160–49200) | R-02; `deploy/staging/turnserver.conf` | — | BLOCKED_EXTERNAL |
| B-03 | SFU ports (UDP 50000–60000, TCP 7881) for group calls > 4 / Live | vlq #67 notes | #67, #97 | BLOCKED_EXTERNAL |
| B-04 | Payment + payout provider keys | R-03; PRODUCTION_KEYS §1 #3–4 | — | BLOCKED_EXTERNAL |
| B-05 | Google Maps key | [18](18_MAPS_LOCATION_PRIVACY.md) §1 | — | BLOCKED_EXTERNAL |
| B-06 | GitHub Actions billing | [28](28_TEST_STRATEGY_AND_RESULTS.md); R-15 | — | BLOCKED_EXTERNAL |
| B-07 | Public domain, DNS, Search Console | 29 P1; [31](31_DECISIONS_ASSUMPTIONS_BLOCKERS.md) | #116 | BLOCKED_EXTERNAL |
| B-08 | S3 off-site backups + media | R-04 | — | BLOCKED_EXTERNAL |
| B-09 | CSAM hash provider + scanner | R-06; [22](22_TRUST_SAFETY_OPERATIONS.md) §5 | — | BLOCKED_EXTERNAL |
| B-10 | Legal review; independent crypto review | 29 P0 | — | BLOCKED_EXTERNAL |
| B-11 | Production environment | PRODUCTION_KEYS §5 | #4 | BLOCKED_EXTERNAL |
| B-12 | iOS: Apple Developer + App Store Connect | PRODUCTION_KEYS §1 #10 | #42 | BLOCKED_EXTERNAL |
| B-13 | Sentry DSN (optional), Firebase key restriction | R-21; PRODUCTION_KEYS §1 #12 | — | BLOCKED_EXTERNAL |

## How to keep this current

Close a row only with evidence (merged PR on develop, staging check, or owner confirmation), the same rule as
[04_RISK_REGISTER.md](04_RISK_REGISTER.md). When PARITY_AUDIT.md lands (PR #106), add its open rows here by reference.
