# 28 · Test strategy and results

## Layers
| Layer | What | Where | Runs |
|---|---|---|---|
| Backend unit/integration/API | 509 pytest tests across 85 files: auth, privacy, authorization, money/ledger, ads, chat/realtime (WebSocket), media, calls, places/orbit, SEO site, push | `backend/tests` | Every PR, on the merge train |
| Security regression | Every `/admin` operation must refuse members and anonymous callers (enumerates the live route table); SEC-1 server-owned settings; media EXIF stripping; rate limits | `test_admin_authz.py`, `test_sec1_settings.py`, `test_media_privacy.py`, `test_hardening.py` | Every PR |
| Migrations | `alembic upgrade head` on an empty Postgres 16 before the suite; up/down/up checked by the author for each new revision | CI step | Every PR |
| Type checks / builds | Mobile `tsc --noEmit`; admin `tsc -b && vite build` | CI step | Every PR |
| Security scan | pip-audit, npm audit, gitleaks, bandit | `scripts/security-scan.sh` | On demand (CI job once Actions billing is restored) |
| Load | k6 steps 10/40/80 readers against staging | `scripts/loadtest/k6-smoke.js`, results in `SCALING.md §2b` | Before releases / sizing changes |
| DR | Restore newest dump into a throwaway DB | `scripts/ops/restore-test.sh`, results in `RUNBOOK.md §4` | Monthly + before migrations |
| Device | Staging APK install + launch + sign-in + Glow + Hush + push on the Android 15 emulator | `evidence/staging-apk/*/SMOKE.md` (git-ignored evidence) | Each staging APK |
| Visual | Playwright capture of every mobile screen (web build) and admin page at 1440 and 390 px, with a register CSV and baseline-vs-later comparison | `scripts` in the coordinator scratchpad; evidence in `evidence/` (git-ignored) | Baseline, interim, final |

## How CI runs today
GitHub Actions has been blocked by account billing since 25 Nov 2026, about 19:39 UTC. Until that is fixed, the coordinator
(vibeloop1) runs the exact `ci.yml` commands locally on **develop + a train of up to 4 PRs merged in order**, against a
dedicated throwaway Postgres. It merges only on a pass and records the result in each merge commit body. Up to 5 failing
tests are re-run once serially and labelled FLAKY in the record. The known flake (scan thread vs seed reset) was fixed in
#82.

## Results (latest recorded)
| Run | Scope | Result |
|---|---|---|
| Train [81,82,89,90] on develop d50a54f | full backend + admin build + mobile tsc | pass (see merge commits of #81, #82, #89, #90) |
| Train [65,67,68] | full | 490 passed, 2 skipped |
| Train [57,56,60,66] | full | pass |
| `test_admin_authz` | all admin operations | 2 passed (no admin endpoint reachable by members or anonymous) |
| Staging APK smoke, 26 Nov 01:46 IST | install, launch, sign-in, Glow, Hush; push delivered 03:26 IST | pass, 0 crashes |
| Hosted web app, 26 Nov 05:05 IST | sign-in + Glow home in Chrome at 390 px | pass, 0 page errors |

## Not covered yet (honest gaps)
- No automated end-to-end UI tests (Detox/Maestro) on the mobile app. Device checks are manual smoke tests plus visual captures.
- No iOS testing. iOS is parked.
- Calls between real devices on mobile data are untested. This needs the AWS TURN ports opened (owner).
- Accessibility (screen reader, dynamic type) is not yet audited. The pass is scheduled as vlq #96.
- Load-test numbers are staging-box numbers only. Production sizing must be re-measured.
