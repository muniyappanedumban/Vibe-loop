# Security master command (owner 19 Dec): what exists, what was added, what is blocked
One file in place of the 30 named reports (owner token rule to 26 Dec). Evidence: file paths below; nothing here is a scan result unless it says so.

## Already in place (reused, not rebuilt)
| Need | Where |
|---|---|
| Source scan (SAST) | Semgrep 1.187.0 in .github/workflows/security.yml, new findings block (baseline + self-test); CodeQL (codeql.yml); bandit high (ci.yml) |
| Secret scan | gitleaks v8.24.3, whole history (ci.yml `secrets`) |
| Dependency scan | pip-audit on the locked requirements, npm audit high/critical for admin, web, mobile, landing (ci.yml `deps-audit`); dependency-review.yml on PRs |
| Upload malware check | backend/app/virus_scan.py |
| RAJI prompt-injection guard + answer rules | rji_models.SYSTEM / DATA_RULE; RAJI tools by allowlist (raji_hush.TOOLS); actions only after a person's yes (raji_yes) |
| Admin: step-up for sensitive routes, second approver, audit log, break-glass, staff scopes | admin/src/StepUp.tsx, breakGlass.ts, staffScope.ts; backend security.audit, approvals |
| Payments: server checks the provider before paid, never a PIN | shop_pay / upi (vibeloop5), signed webhooks |
| Hush: end-to-end text, private mode, secret chat (server keeps a message only until delivered) | e2ee_*, more_chat.private, secret_chat.py |

## Added 19 Dec
- Trivy job (security.yml): Dockerfile/config checks + dependency check, fails on CRITICAL with a fix; CycloneDX SBOM kept 30 days as a build file.

## Blocked or needs the owner
| Item | Why |
|---|---|
| Running scanners on this Mac | none installed here (semgrep, trivy, gitleaks...); installing is a download and needs the owner's yes. They run in GitHub CI already. |
| Strix, OWASP ZAP, Nuclei active tests | need an approved staging target list and a free model that can drive Strix; never against production. |
| MobSF | needs the signed APK and a local MobSF install (download). |
| Wazuh, Falco, Prometheus/Grafana, DefectDojo, Dependency-Track | each is a running service on a server: server size and cost need the owner's yes. |
| Security Control Centre page in admin | worth building only once scan results are stored on the server; today they live in GitHub CI. |
| Load tests (1M users etc.) | not measured; no claim made. |
