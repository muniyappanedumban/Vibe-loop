# Test evidence — India-only Master Admin Control (§15) · aggregated by vibeloop6 (vlq #317)
Only runs that actually happened, with command, code, environment and result. Nothing here is inferred from a screen or a mock.
Environment for all rows unless noted: this Mac, throwaway Postgres 16 in Docker (tmpfs, Project=vibeloop), Python 3.14 venv, no network calls to paid services, sandbox money only.

| Date | Code (SHA / branch) | What | Command | Result | Notes |
|---|---|---|---|---|---|
| 2026-11-28 | develop `b7274465` | Alembic heads | `alembic heads` | PASS: single head `d2a4b6c8e0f1` | |
| 2026-11-28 | develop `b7274465` | Mobile type check · Admin type check + production build | `npx tsc --noEmit` (mobile, admin) · `npm run build` (admin) | PASS · PASS · PASS | |
| 2026-11-28 | wave-1 `428b7b8d` | Alembic · mobile tsc · admin tsc + build | as above | PASS · PASS · PASS · PASS | backend full suite on this SHA was stopped (superseded) — no result claimed |
| 2026-11-28 | wave-1 `68f1ec61` | Backend full suite (-n 4) · mobile npm ci + tsc · admin npm ci + tsc + build | `pytest -q -n 4 --timeout=300 tests` | see vibeloop1 report / next row update | vibeloop1 reports 1 real failure (`test_business_brands`, early "reason" call) being fixed by vibeloop2 |
| 2026-11-28 | `qa/vibe-reach-acceptance` (#484) on develop + #313 stack + #278 + #269 + #487 + hiring + #489 + #490 (local integration) | Vibe Reach §24 acceptance A01–A20 | `python scripts/vibe_reach_acceptance.py` | 15 PASS · 1 PARTIAL (A13 reason on money switch) · 1 NOT RUN (A17 devices) · 4 owned by others | register: `docs/registers/VIBE_REACH_ACCEPTANCE.md` |
| 2026-11-28 | `feature/india-only-admin-learn-vibeloop6` (#494) | India-only §02 base | `pytest -q -n 4 tests/test_v2.py test_v3 test_v4 test_v5 test_auth_otp_v2 test_zones_hierarchy test_promotions test_bi test_geo_india` | PASS 125 | test_v2 theme test moved from zone:GLOBAL to zone:IN-SOUTH |
| 2026-11-28 | `feature/india-s14-support-roles-vibeloop6` | §14 support contact + support/Pulse/Connect/roles regression | `pytest -q tests/test_seed_support_contact.py test_support_help test_pulse test_connect test_admin_roles` | PASS 38 | |
| 2026-11-28 | `task/54-sealed-plan-vibeloop1` #293, #318, #452, #368 | Security review (Sealed E2EE, chat backup, refresh tokens) | code review + `sealed-policy-test.mjs`, `backup-test.mjs` | Signed off (no blockers); LOWs listed on each PR | review comments on the PRs |
| 2026-11-28 | #485 + #487 | Hush ads safety review | code review + A05/A05b acceptance tests | Signed off as a safety review only; switches stay OFF (see B-HUSH-ADS) | |
