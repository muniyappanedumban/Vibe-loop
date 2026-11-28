# Test evidence — India-only Master Admin Control (§15) · aggregated by vibeloop6 (vlq #317)
Only runs that actually happened, with command, code, environment and result. Nothing here is inferred from a screen or a mock.
Environment for all rows unless noted: this Mac, throwaway Postgres 16 in Docker (tmpfs, Project=vibeloop), Python 3.14 venv, no network calls to paid services, sandbox money only.

| Date | Code (SHA / branch) | What | Command | Result | Notes |
|---|---|---|---|---|---|
| 2026-11-28 | develop `b7274465` | Alembic heads | `alembic heads` | PASS: single head `d2a4b6c8e0f1` | |
| 2026-11-28 | develop `b7274465` | Mobile type check · Admin type check + production build | `npx tsc --noEmit` (mobile, admin) · `npm run build` (admin) | PASS · PASS · PASS | |
| 2026-11-28 | wave-1 `428b7b8d` | Alembic · mobile tsc · admin tsc + build | as above | PASS · PASS · PASS · PASS | backend full suite on this SHA was stopped (superseded) — no result claimed |
| 2026-11-28 | wave-1 `68f1ec61` | Backend full suite (-n 4) · mobile npm ci + tsc · admin npm ci + tsc + build | `pytest -q -n 4 --timeout=300 tests` | 1009 passed · 2 failed (test_business_brands — fixed in 0a566ecd; test_pulse retention — flaky under -n 4, passes alone) · 7 skipped · 2 xfailed · mobile tsc PASS · admin tsc + build PASS | staging deployed at 0a566ecd by vibeloop1 |
| 2026-11-28 | `qa/vibe-reach-acceptance` (#484) on develop + #313 stack + #278 + #269 + #487 + hiring + #489 + #490 (local integration) | Vibe Reach §24 acceptance A01–A20 | `python scripts/vibe_reach_acceptance.py` | 15 PASS · 1 PARTIAL (A13 reason on money switch) · 1 NOT RUN (A17 devices) · 4 owned by others | register: `docs/registers/VIBE_REACH_ACCEPTANCE.md` |
| 2026-11-28 | `feature/india-only-admin-learn-vibeloop6` (#494) | India-only §02 base | `pytest -q -n 4 tests/test_v2.py test_v3 test_v4 test_v5 test_auth_otp_v2 test_zones_hierarchy test_promotions test_bi test_geo_india` | PASS 125 | test_v2 theme test moved from zone:GLOBAL to zone:IN-SOUTH |
| 2026-11-28 | `feature/india-s14-support-roles-vibeloop6` | §14 support contact + support/Pulse/Connect/roles regression | `pytest -q tests/test_seed_support_contact.py test_support_help test_pulse test_connect test_admin_roles` | PASS 38 | |
| 2026-11-28 | `task/54-sealed-plan-vibeloop1` #293, #318, #452, #368 | Security review (Sealed E2EE, chat backup, refresh tokens) | code review + `sealed-policy-test.mjs`, `backup-test.mjs` | Signed off (no blockers); LOWs listed on each PR | review comments on the PRs |
| 2026-11-28 | #485 + #487 | Hush ads safety review | code review + A05/A05b acceptance tests | Signed off as a safety review only; switches stay OFF (see B-HUSH-ADS) | |
| 2026-11-28 | staging `0a566ecd` (live) | Read-only security pass | curl: /health/ready, admin routes no-auth, CORS preflight, headers, Hush slots, robots | PASS: admin 401, foreign-origin preflight refused, HSTS/nosniff/DENY, Hush ad-free (#487 not deployed), robots Disallow; LOW: /docs public on staging only | no server changes |
| 2026-11-28 | develop `b7274465` | Backend full suite (serial) | `pytest -q -p no:xdist tests` | 814 passed · 3 failed (LifeReel PDF: reportlab not installed locally → 503) · 1 skipped | env-only failures |
| 2026-11-28 | `task/318-price-book-canonical` 9ace6e56 | Pricing gate + §10 acceptance (#497) | `pytest tests/test_pricing_policy.py tests/test_pricing_acceptance.py` | 16 passed · 1 skipped (ads card not on branch) | slab owner case 60 units = ₹240 |
| 2026-11-28 | `task/320-ads-rate-defaults` 8bd43948 · `task/plans-off` 438f573f | P-05 ads rate card · P-03 seeded plans off | single-test runs | PASS · PASS (P-03 control FAILS without fix) | |
| 2026-11-28 | `task/339-share-deeplinks` 924b1583 | Deep links §18 + Host-header probe | `pytest tests/test_deep_links.py` + spoofed Host | 7 passed; injection fixed (was: share URL http://evil.example/…) | |
| 2026-11-28 | `task/331-creator-passport` 0eaca456 (+ #325) | media rights + passport + price book | `pytest tests/test_media_rights.py tests/test_passport.py tests/test_price_book.py` | 21 passed | watermark label only (not burned in) |
| 2026-11-28 | `task/318-perms-areas` 00517098 | staff roles/step-up/private data/authz + price book | `pytest test_staff_security test_staff_stepup test_staff_private_data test_admin_roles test_price_book test_admin_authz` | 60 passed | |
| 2026-11-28 | `qa/social-acceptance` (#500) on 0a566ecd | Social spec T1–T28 | `python scripts/social_acceptance.py` | 9 PASS · 5 PARTIAL · 14 NOT RUN (device/not built) · 0 FAIL | register docs/registers/SOCIAL_ACCEPTANCE.md |
| — | — | Device / store tests (APK install, iOS, real phones) | — | NOT RUN | no device in these runs (B-DEV-1) |
