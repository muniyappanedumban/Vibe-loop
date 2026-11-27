# Repository audit

Status as of 27 Nov 2026, develop @ 4017456

Summary: [ENTERPRISE_COMPLETENESS_AUDIT.md](../ENTERPRISE_COMPLETENESS_AUDIT.md) (not at this sha, lands with PR #169) · [00_CURRENT_STATE_AUDIT.md](../00_CURRENT_STATE_AUDIT.md) · [03_ARCHITECTURE_AS_IS.md](../03_ARCHITECTURE_AS_IS.md) · [ARCHITECTURE.md](../ARCHITECTURE.md)

## Layout and size (`git ls-files`)

781 tracked files. LOC counts only code files (py, ts, tsx, js, mjs, sql, sh, css, html), not lockfiles.

| Folder | Files | Code LOC | What it is |
|---|---|---|---|
| backend/ | 344 | 42,100 | FastAPI + Alembic (Python) |
| mobile/ | 162 | 17,944 | Expo / React Native app (TS); also served as web `/app/` |
| landing/ | 111 | 4,663 | Public website (Vite + React, prerendered) |
| admin/ | 43 | 5,298 | Admin "Mission Control" (Vite + React) |
| scripts/ | 16 | 1,877 | Icons, booklets, crawls, smoke, API validation, ops |
| deploy/ | 23 | 119 | Staging compose, Caddy, backup, TURN |
| docs/ | 72 | 47 | Specs, audits, registers |
| .github/, .claude/, root | 9 | 0 | CI workflows, README, SETUP |

Top file types: 342 .py, 146 .tsx, 72 .md, 63 .ts, 21 .json, 19 .webp, 19 .jpg, 18 .png, 16 .mjs.

## Tests

`backend/tests`: 114 `test_*.py` files, 598 `def test_` functions (parametrised tests make the run count higher: 603 passed, 2 skipped in the local CI on #163). Results: [../testing/TEST_PLAN_AND_RESULTS.md](../testing/TEST_PLAN_AND_RESULTS.md).

## Where the audits live

| Topic | Doc |
|---|---|
| Features and gaps | [FEATURE_GAP_MATRIX.md](FEATURE_GAP_MATRIX.md) |
| Security and privacy | [SECURITY_AND_PRIVACY_AUDIT.md](SECURITY_AND_PRIVACY_AUDIT.md), [../security/THREAT_MODEL.md](../security/THREAT_MODEL.md) |
| Dependencies and licences | [DEPENDENCY_AND_LICENSE_AUDIT.md](DEPENDENCY_AND_LICENSE_AUDIT.md), [../SUPPLY_CHAIN_SECURITY_AUDIT.md](../SUPPLY_CHAIN_SECURITY_AUDIT.md) |
| Media assets | [MEDIA_ASSETS_AUDIT.md](MEDIA_ASSETS_AUDIT.md) |
| Operations | [../operations/BACKUP_AND_RECOVERY.md](../operations/BACKUP_AND_RECOVERY.md), [../operations/DEPLOYMENT_AND_ROLLBACK.md](../operations/DEPLOYMENT_AND_ROLLBACK.md) |
| Release | [../release/RELEASE_NOTES.md](../release/RELEASE_NOTES.md), [../29_RELEASE_ACCEPTANCE_CHECKLIST.md](../29_RELEASE_ACCEPTANCE_CHECKLIST.md) |
