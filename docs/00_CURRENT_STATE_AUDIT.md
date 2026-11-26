# 00 · Current state audit

Status as of 26 Nov 2026, develop @ c8b5174. Staging only; there is no production environment (vlq #4).
This is the one-page "what exists" view. It is built from the code and from the detailed docs, which it links instead of
repeating. Status words: VERIFIED (checked on staging or a device, with evidence) / IMPLEMENTED_NOT_VERIFIED (built and
covered by CI tests, not yet checked on staging or a device) / PARTIAL / MISSING / BLOCKED_EXTERNAL / UNKNOWN.

Evidence of verification comes from [28_TEST_STRATEGY_AND_RESULTS.md](28_TEST_STRATEGY_AND_RESULTS.md) (staging APK
smoke 26 Nov: install, launch, sign-in, Glow, Hush, push; hosted web app sign-in + Glow home) and
[SCALING.md §2b](SCALING.md) (k6 on staging). Anything else is at most IMPLEMENTED_NOT_VERIFIED.
The older row-by-row audit is [GAP_REGISTER.md](GAP_REGISTER.md) (17 Nov, 230 rows); many of its MISSING rows have
since shipped (see [01_FEATURE_GAP_REGISTER.md](01_FEATURE_GAP_REGISTER.md)).

## 1. Glow (social)

| Item | Evidence | Status |
|---|---|---|
| Glow home + feed loads on device | 28 §Results (APK smoke, web app 390 px) | VERIFIED |
| Feed modes + ranking (L3 feed v2) | `routes_feed.py`, `ranking.py`, `routes_ranking.py`; PR #24 | IMPLEMENTED_NOT_VERIFIED |
| Posts: photo, video, thought, poll, audio, multi-media picker | `main.py` post create; `features.audioPosts`; V7-MEDIA PR #62 (merged) | IMPLEMENTED_NOT_VERIFIED |
| Video trim/speed render (FFmpeg) | `render.py`, `routes_render.py`, `render_loop` in `main.py` lifespan; vlq #14, #19 | IMPLEMENTED_NOT_VERIFIED |
| Multi-clip editor (split/concat, music, voice-over) | vlq #49 open; `Editor` is in `DEMO_ONLY_SCREENS` (`config_resolver.py`) | MISSING |
| Blinks + interactive stickers, highlights, archive | `routes_blink_stickers.py`, `routes_highlights.py`; vlq #13 | IMPLEMENTED_NOT_VERIFIED |
| Darkroom (crop/rotate, stickers, drawing) | `routes_signature.py`, `mobile/src/components/PhotoEditor.tsx`; vlq #44 | IMPLEMENTED_NOT_VERIFIED |
| Sounds library + audio post player in feed | `models_sounds.py`; admin `pages/Sounds.tsx`; player UI vlq #66 in progress | PARTIAL |
| Search v2 (typo-tolerant, pg_trgm) | PR #42; `features.searchV2` | IMPLEMENTED_NOT_VERIFIED |
| Places, Nearby, Orbit Map | [18_MAPS_LOCATION_PRIVACY.md](18_MAPS_LOCATION_PRIVACY.md); `features.orbit` off | IMPLEMENTED_NOT_VERIFIED; Google results BLOCKED_EXTERNAL (Maps key) |
| Live broadcasting (Glow Live) | vlq #97 open; `Live` in `DEMO_ONLY_SCREENS` | MISSING |
| Auto captions, AR lenses | vlq #98 open | MISSING |
| Shopping tags on posts | vlq #118 in progress | PARTIAL |
| Onboarding v2 (Vibe Quiz, presets) | API merged (PR #49, `routes_onboarding.py`); mobile half vlq #34 in progress | PARTIAL |

## 2. Hush (messaging)

| Item | Evidence | Status |
|---|---|---|
| Hush loads on device, push delivered | 28 §Results (APK smoke, push 03:26 IST) | VERIFIED |
| Chats, groups, Moods, Hoods, Hood Watch moderation | `routes_chat.py`, `routes_hoods_mod.py`; vlq #46, #47 | IMPLEMENTED_NOT_VERIFIED |
| Realtime (WebSocket `/ws`, typing, receipts, presence) | `realtime.py`; WS connect measured in SCALING §2b | VERIFIED (connect under load); features IMPLEMENTED_NOT_VERIFIED |
| 1:1 encryption (NaCl box, text only) | [19_HUSH_ENCRYPTION_THREAT_MODEL.md](19_HUSH_ENCRYPTION_THREAT_MODEL.md) | PARTIAL (no forward secrecy, no groups/media; upgrade vlq #54) |
| Reactions, reply, forward, delete-for-everyone, media gallery | vlq #82 open; delete-for-me + per-chat media in PR #75 (open per [02](02_PR_TASK_RECONCILIATION.md)) | PARTIAL |
| 1:1 calls | `calls.py`; coturn in `deploy/staging/docker-compose.yml` | BLOCKED_EXTERNAL on mobile data (AWS TURN ports, [04](04_RISK_REGISTER.md) R-02) |
| Group calls (mesh, ≤ 4) | `group_calls.py`, `limits.groupCallMax: 4`; decision in [31](31_DECISIONS_ASSUMPTIONS_BLOCKERS.md) | IMPLEMENTED_NOT_VERIFIED; SFU not deployed (no LiveKit service in staging compose) |
| Notes bubble above chat list | vlq #119 open | MISSING |
| Multi-device / web client for Hush | GAP-1 vlq #75; 19 says no multi-device keys | MISSING |

## 3. Money and ads

| Item | Evidence | Status |
|---|---|---|
| Ledger spine, commission, Books, GST snapshots, finance position | [16](16_LEDGER_SPINE_ACCOUNTING.md), [17](17_COMMISSION_ENGINE.md); `journal.py`, `gst.py`, `routes_finance_dash.py` | IMPLEMENTED_NOT_VERIFIED |
| Subscriptions, tips, gifts, memberships, store | `routes_subs.py`, `routes_earn.py`; money flags off in `BASE` (`MONEY_FLAGS`) | IMPLEMENTED_NOT_VERIFIED |
| Real payments, refunds, payouts | providers in `backend/app/providers/`; staging uses sandbox (`config.SANDBOX_MONEY`) | BLOCKED_EXTERNAL (provider keys, R-03) |
| Maker-checker for money actions | `makerchecker.py` (PR #52); admin Approvals inbox vlq #80 open | PARTIAL |
| Fraud & risk detectors | `routes_risk.py`, `risk_loop` | IMPLEMENTED_NOT_VERIFIED |
| Reconciliation + settlement auto-fetch | `routes_recon.py`, `recon_loop`; settlement APIs vlq #121 in progress | PARTIAL |
| Adworks, auction, formats, India billing | `routes_ads.py`, `ads_auction.py`, `routes_ad_creatives.py`, `routes_ad_billing.py` | IMPLEMENTED_NOT_VERIFIED |
| Ad measurement, in-app ad surfaces, web Ads Manager | vlq #112 / #71, #74, #73 open | MISSING / PARTIAL |
| Spark Boost | [15](15_ADS_AND_SPARK_BOOST_INTERACTION.md); vlq #115 in progress | PARTIAL |
| Creator KYC UI | backend PR #54; UI vlq #86 open | PARTIAL |

## 4. Admin (Mission Control)

| Item | Evidence | Status |
|---|---|---|
| Every admin endpoint refuses non-staff | `test_admin_authz.py`; [29](29_RELEASE_ACCEPTANCE_CHECKLIST.md) P0 ticked | IMPLEMENTED_NOT_VERIFIED (CI only) |
| Role matrix, switches, User App Settings, Vitals, BI, Sounds, Location | `perms.py`, `admin/src/App.tsx`, `admin/src/pages/*` | IMPLEMENTED_NOT_VERIFIED |
| Trust & safety desks | [22_TRUST_SAFETY_OPERATIONS.md](22_TRUST_SAFETY_OPERATIONS.md) | IMPLEMENTED_NOT_VERIFIED |
| Staff 2FA mandatory | `security.staffMfaRequired` exists, default off (commit 6da8139) | PARTIAL |
| Alert paging (email/SMS/Slack) | 29 P0 unticked; R-14 | MISSING |

## 5. Platform and infra

| Item | Evidence | Status |
|---|---|---|
| Staging stack (Caddy, api, web, db, redis, backup, turn) | `deploy/staging/docker-compose.yml`; [03](03_ARCHITECTURE_AS_IS.md) | VERIFIED (serves the APK and web smoke) |
| Capacity of staging box | SCALING §2b: ≈ 20–25 req/s ceiling | VERIFIED |
| Nightly backups + restore drill | `deploy/staging/backup.sh`; RUNBOOK §4 (29 ticked) | VERIFIED; off-site copy MISSING (S3, R-04) |
| Media on object storage / CDN | `MEDIA_DIR` volume; no S3 code in `backend/app` | MISSING |
| CI on GitHub Actions | blocked by billing since 25 Nov ([28](28_TEST_STRATEGY_AND_RESULTS.md)) | BLOCKED_EXTERNAL |
| Observability (metrics, error ring, optional Sentry) | `observability.py`; `SENTRY_DSN` empty by default | IMPLEMENTED_NOT_VERIFIED; Sentry BLOCKED_EXTERNAL |
| Public website | `landing/` + `web` service (PR #99), `public_site.py` (PR #72) | IMPLEMENTED_NOT_VERIFIED; domain + Search Console BLOCKED_EXTERNAL |
| iOS build pipeline | vlq #42 open, PR #29 open | MISSING |
| Production environment | vlq #4 open | MISSING |

## 6. Compliance

| Item | Evidence | Status |
|---|---|---|
| IT Rules grievance SLAs, legal-order intake | [COMPLIANCE.md](COMPLIANCE.md) (PR #70, #80 merged) | IMPLEMENTED_NOT_VERIFIED; Grievance Officer page not published (CONFIG) |
| DPDP guardian consent + nominee (API) | PR #80; mobile screens vlq #107 open; `safety.parentalConsent` off ([04](04_RISK_REGISTER.md) R-08) | PARTIAL |
| Erasure purges analytics/security rows | PR #80 (PRIV-1) | IMPLEMENTED_NOT_VERIFIED; add-on tables UNKNOWN |
| Photo EXIF/GPS stripping | PR #91 merged; `media_privacy.py`, `test_media_privacy.py` | IMPLEMENTED_NOT_VERIFIED |
| CSAM hash matching / scanner | doc 22 §5; `safety.scanUploads` off | BLOCKED_EXTERNAL |
| Legal review, independent crypto review | 29 P0 | BLOCKED_EXTERNAL |
| Accessibility, localisation | [25](25_ACCESSIBILITY_LOCALIZATION.md); vlq #96 | PARTIAL |
| Security controls overview | [26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md) | see doc 26 |

## UNKNOWN

- Not merged into develop at c8b5174 (checked with `git log --merges`): PRs #29, #69, #71, #73, #74, #75, #77, #79,
  #83, #84, #86, #87, #88, #92. Their features are counted as not present. Newer PR numbers (above #105) were not checked.
- Which features have been exercised by hand on staging beyond the APK/web smoke in doc 28.
