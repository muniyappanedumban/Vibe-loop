# Security scan (vlq #94)

Run: `scripts/security-scan.sh`. The report goes to a temp folder, or set `OUT=/path`. It needs Python 3 and Docker (or a local `gitleaks`). The scan installs nothing into the project.

| Step | Tool | Fails on |
|---|---|---|
| 1 | pip-audit on `backend/requirements.txt` | any known CVE |
| 2 | bandit on `backend/app` | HIGH severity with medium+ confidence |
| 3 | npm audit (`--omit=dev`) on admin + mobile | high / critical |
| 4 | gitleaks on the full git history (all refs), using `.gitleaks.toml` | any unreviewed secret |

Exit codes: 0 means clean, 1 means there are findings to fix, 2 means a scanner could not run.
Not in CI yet: GitHub Actions is blocked by billing. vibeloop1 owns `.github/workflows` and will add a job that runs this script.

## First run — 26 Nov 2026, develop @ 20c7e2c

| Check | Result | Verdict |
|---|---|---|
| pip-audit | 0 vulnerabilities | clean |
| npm audit admin | 0 | clean |
| npm audit mobile | 0 high/critical; 4 moderate (minimatch ReDoS via `expo` → `@expo/fingerprint`, a build-time path) | not exploitable at runtime; take the fix with the next Expo SDK upgrade |
| gitleaks | 3 raw hits → 0 after review | `mobile/google-services.json` Firebase key is public by design. **Owner action:** restrict it in Google Cloud Console to package `app.vibeloop.mobile(.staging)` + signing SHA-1. The `test_v3.py` value is a fake fixture. Both are allowlisted in `.gitleaks.toml` |
| bandit HIGH | 1: B324 `config_resolver.py:82` SHA-1 | false positive. It is a theme cache key, not a security use. Fixed in GitHub PR #68 (`usedforsecurity=False`) |
| bandit MEDIUM | 1: B608 `routes_trust.py:102` f-string SQL | accepted false positive (do not suppress inline). The table and column names come from the constant `PURGE_DELETE`, and the user id is a bound parameter |
| bandit LOW | 24 (try/except/pass, subprocess for ffmpeg, test passwords) | reviewed, informational |

Once PR #67 and PR #68 are both merged, the scan exits 0.
