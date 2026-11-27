# Supply chain security audit

Status as of 27 Nov 2026, develop @ 9b249c4. The scans were run on 27 Nov at 06:20–06:26 IST, on this commit, from this Mac.
Status words: VERIFIED COMPLETE / PARTIAL / MISSING / BROKEN / BLOCKED. Related: [SECURITY_SCAN.md](SECURITY_SCAN.md)
(how the scan works), [26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md).

## 1. Scan results (`scripts/security-scan.sh`, 27 Nov)

| Check | Result | Verdict |
|---|---|---|
| pip-audit (backend, 16 requirements, 48 resolved packages) | 0 known vulnerabilities | VERIFIED COMPLETE for today |
| npm audit admin (prod deps) | 0 | VERIFIED COMPLETE for today |
| npm audit mobile (prod deps) | 0 high/critical; 4 moderate (minimatch ReDoS via `expo` → `@expo/fingerprint`, build-time only) | PARTIAL: fix comes with the next Expo SDK bump |
| gitleaks (full history, all refs, `.gitleaks.toml`) | 0 after the reviewed allowlist | VERIFIED COMPLETE for today |
| bandit HIGH | 1 new: B324 `backend/app/sandbox.py:47`, SHA-1 used to build a readable sandbox reference string (`SBX-…`) | False positive (not a security use). The one-line fix is `usedforsecurity=False`. Owner: vibeloop3 (sandbox) |
| bandit MEDIUM | 2: B608 `routes_trust.py:106` (constant table names, bound uid) and `routes_vitals.py:94` (table names from the constant `BACKLOGS`) | Accepted false positives |

The scan exits 1 only because of the B324 line above. It isn't in CI yet: GitHub Actions is billing-blocked (BLOCKED).

## 2. SBOM (CycloneDX JSON) — `docs/sbom/`

| File | Scope | Components |
|---|---|---|
| `backend-python.cdx.json` | `backend/requirements.txt`, resolved by pip-audit | 48 |
| `mobile-npm.cdx.json` | `mobile/package-lock.json`, prod deps (`npm sbom --omit dev --package-lock-only`) | 567 |
| `admin-npm.cdx.json` | `admin/package-lock.json`, prod deps | 3 |
| `landing-npm.cdx.json` | `landing/package-lock.json`, prod deps | 4 |

Regenerate with:
`pip-audit -r backend/requirements.txt -f cyclonedx-json -o docs/sbom/backend-python.cdx.json`, then
`(cd <app> && npm sbom --sbom-format cyclonedx --package-lock-only --omit dev) > docs/sbom/<app>-npm.cdx.json`.
**Not covered:** container base images and OS packages (ffmpeg from Debian apt), and the coturn, postgres, redis and caddy images. Scan those with an image scanner such as Trivy or Grype before production (MISSING).

## 3. Controls

| Control | Evidence | Status |
|---|---|---|
| Dependency vulnerability scanning | `scripts/security-scan.sh` (pip-audit, npm audit) | PARTIAL. Manual only; CI job BLOCKED by billing |
| Secret scanning | gitleaks on the full history + `.gitleaks.toml` | PARTIAL. Manual only |
| SAST | bandit (Python). There is no JS/TS SAST | PARTIAL |
| SBOM | CycloneDX files in `docs/sbom/` (this PR) | PARTIAL. Not regenerated automatically; images not covered |
| **Python dependency pinning** | `backend/requirements.txt` has 16 lines, all `>=` and none `==`, with no lock file and no `--require-hashes`. `deploy/Dockerfile` runs `pip install -r requirements.txt`, so every image build can pull newer versions | **MISSING**: a build is not reproducible |
| JS dependency pinning | `package-lock.json` in admin, mobile and landing; installs use `npm ci` in CI and local scripts | VERIFIED COMPLETE (lock files present) |
| Container image pinning | `python:3.12-slim`, `node:22-alpine`, `node:24-alpine`, `caddy:2-alpine`, `postgres:16-alpine`, `redis:7.4-alpine` and `coturn/coturn:4.6` are tags, not digests | MISSING: tags can change underneath |
| GitHub Actions pinning | `actions/checkout@v7`, `setup-node@v7`, `setup-python@v7`, `setup-java@v6`, `cache@v6` and `upload-artifact@v7` are pinned by major tag, not commit SHA | PARTIAL. First-party actions; pin to SHA for production |
| Automated update PRs (Dependabot/Renovate) | No `.github/dependabot.yml` | MISSING |
| Signed artifacts | Android APK signed with the staging release key (`mobile/plugins/withReleaseSigning.js`). No provenance or attestation for container images | PARTIAL |
| Build isolation | Staging images are built on the EC2 host during deploy (`docker compose up --build`) | PARTIAL. Build and run on the same host |
| Third-party runtime services | Razorpay, Cashfree, MSG91, Google Maps, Expo push, optional scanner and Sentry, configured in Admin → Plugs and encrypted with `MASTER_KEY` | Vendor list in [PRODUCTION_KEYS.md](PRODUCTION_KEYS.md). No vendor security review is recorded (MISSING) |

## 4. Recommended fixes (in order)

1. Pin the Python dependencies: generate `requirements.lock` with `pip-compile --generate-hashes`, install with `--require-hashes` in `deploy/Dockerfile`, and keep `requirements.txt` as the input file. Owner: vibeloop1 (Dockerfile) together with whoever adds deps.
2. Pin the base images by digest in `deploy/Dockerfile`, `deploy/staging/*` and `landing/Dockerfile`, and pin Actions by SHA.
3. When billing is back, add a CI job that runs `security-scan.sh`, regenerates `docs/sbom/`, and runs Trivy on the built images.
4. Add Dependabot (pip, npm, docker, github-actions), weekly.
5. Make the one-line B324 fix in `sandbox.py`.
