# Test plan and results

Status as of 27 Nov 2026, develop @ 4017456

Strategy and full results: [28_TEST_STRATEGY_AND_RESULTS.md](../28_TEST_STRATEGY_AND_RESULTS.md). Staging acceptance run: [RELEASE_ACCEPTANCE_EVIDENCE.md](../RELEASE_ACCEPTANCE_EVIDENCE.md). Checklist: [29_RELEASE_ACCEPTANCE_CHECKLIST.md](../29_RELEASE_ACCEPTANCE_CHECKLIST.md).

## Latest numbers

| Check | Result | Source |
|---|---|---|
| API journeys (`scripts/smoke_staging.py`) | 13 / 13 PASS | RELEASE_ACCEPTANCE_EVIDENCE (staging @ 84f0eaf, 27 Nov) |
| Admin RBAC sweep (`scripts/validate_api.py`) | 146 routes, 0 failures (16 path-param routes not swept) | same |
| INR / IST / locale sweep (`validate_api.py`) | 14 / 14 endpoints, 0 failures | same |
| Web `/app/` crawl (`scripts/crawl-mobile.mjs`) | 137 screens, 131 clean, no user-facing broken screen | same |
| Backend pytest | ~603 passed, 2 skipped (local CI on #163). The LifeReel PDF tests need `reportlab` (listed in `backend/requirements.txt`) installed locally | merge commit for #163 |
| Admin build, mobile `tsc` | ok | same |
| GitHub Actions | BLOCKED (billing) | — |

Backend suite size: 114 test files, 598 test functions in `backend/tests`.

## Scripts (`scripts/`)

`smoke_staging.py`, `validate_api.py`, `crawl-mobile.mjs`, `e2e-mobile.mjs`, `smoke-mobile.mjs`, `verify.mjs`, `shoot-mobile.mjs`, `shoot-admin.mjs`, `security-scan.sh`, `loadtest/`, `ops/` (backup-db.sh, restore-test.sh), plus non-test tools `make-icons.mjs`, `make-booklets.mjs`, `gen_docs.py`.
