# Security & privacy findings — consolidated register

Status as of 27 Nov 2026 (second pass, develop @ 87e0f3c + open PRs named per row). One list of every security or privacy finding raised by the sessions so far, with
the fix and the evidence. The detail stays in the source docs; this page tracks status.
Status words (owner's vocabulary): VERIFIED COMPLETE (a test or a recorded staging run proves the fix) / PARTIALLY COMPLETE / MISSING /
BROKEN / NOT APPLICABLE / BLOCKED. Severity S0 (critical) → S3 (low).

Sources: [SECURITY_SCAN.md](SECURITY_SCAN.md), [SUPPLY_CHAIN_SECURITY_AUDIT.md](SUPPLY_CHAIN_SECURITY_AUDIT.md),
[26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md), [IDENTITY_AND_ACCOUNT_LIFECYCLE.md](IDENTITY_AND_ACCOUNT_LIFECYCLE.md),
[DATA_GOVERNANCE_REGISTER.md](DATA_GOVERNANCE_REGISTER.md), [19_HUSH_ENCRYPTION_THREAT_MODEL.md](19_HUSH_ENCRYPTION_THREAT_MODEL.md),
[MASTER_GAP_REGISTER.csv](MASTER_GAP_REGISTER.csv) (LEDGER-1…15), [ENTERPRISE_RISK_REGISTER.csv](ENTERPRISE_RISK_REGISTER.csv),
[RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md).

## 1. Fixed (merged)

| ID | Finding | Sev | Fix (PR) | Evidence | Status |
|---|---|---|---|---|---|
| SEC-1 | `PUT /settings` let users overwrite server-owned keys (lift their own spam restriction, reopen the appeal window, change deletion state) | S1 | Server-owned keys dropped and stripped (#76) | `tests/test_sec1_settings.py` | VERIFIED COMPLETE |
| PRIV-1 | Erasure left analytics and security history behind, and export omitted it | S1 | Explicit purge list + `activity` in export (#80) | `tests/test_dpdp.py::test_erasure_and_export_cover_analytics` | VERIFIED COMPLETE |
| R-ENT-10 | Erasure missed 184 of 213 user-linked columns, because the anonymised users row means FK cascades never fire | S1 | Purge every user-FK table except a reasoned `PURGE_KEEP` list; new tables erased by default (#123) | `tests/test_purge_all.py` | VERIFIED COMPLETE |
| F2 | No HSTS on the API and admin hosts | S2 | `Strict-Transport-Security` in the staging Caddyfile (#91) | `deploy/staging/Caddyfile` | PARTIALLY COMPLETE (in config; header not re-checked on the live host in this pass) |
| F3 | 2FA optional for staff | S2 | `security.staffMfaRequired` switch, default off (#95) | `tests/test_hardening2.py` | PARTIALLY COMPLETE: the switch works, but it's **off**. Production gate: turn it on (Owner) |
| F4 | Photos kept EXIF/GPS | S1 | `media_privacy.py` strips JPEG/PNG/WebP metadata and video metadata via ffmpeg (#91) | `smoke_staging.py` "upload + EXIF stripped" PASS on staging; QA A1 ffprobe PASS | VERIFIED COMPLETE |
| B324 | SHA-1 flagged by bandit (theme hash, sandbox ref) | S3 | `usedforsecurity=False` (#68, #132) | `backend/app/sandbox.py`, scan | VERIFIED COMPLETE |
| LEDGER-7 | **P0:** marking a *paid* payout "failed" put money back with no maker-checker | S0 | Gated by the `payout.failed` executor (#130) | `tests/test_ledger_audit.py` | VERIFIED COMPLETE |
| LEDGER-6 | Split refunds dodged the approval threshold | S1 | Threshold on the order's total refunded (#130) | `tests/test_ledger_audit.py` | VERIFIED COMPLETE |
| LEDGER-8 | Double-approve race could execute twice | S1 | Approval row locked in `decide` (#130) | `tests/test_ledger_audit.py` | VERIFIED COMPLETE |
| LEDGER-1 | Razorpay webhook dedupe keyed on the unsigned event-id header | S2 | Dedupe on the signed body hash (#130) | `tests/test_ledger_audit.py` | VERIFIED COMPLETE |
| ADMIN-3 | No transaction monitor for suspicious money movement | S2 | Tx Monitor (#135) | PR #135 tests | VERIFIED COMPLETE (per #135) |
| ACCT-1 | No email change and no recovery when the email is lost | S1 | Dual-code email change + 2FA re-auth + 72 h payout cool-down; staff-assisted recovery (#134) | `tests/test_recovery.py` | VERIFIED COMPLETE |
| BK-1 | Staging backups kept 7 days with no checksum (RUNBOOK says 14) | S2 | 14 days + `.sha256` per dump (#128) | Container test in PR #128; local restore drill | VERIFIED COMPLETE (staging effect after the next `backup` restart) |
| R-ENT-11 | Python deps unpinned; no Dependabot | S2 | `requirements.lock` with hashes, `--require-hashes` in the Dockerfile and CI, Dependabot (#129) | Image build test in #129 | VERIFIED COMPLETE |
| DPDP-s9/s14 | No guardian consent for under-18s; no nominee | S1 | Guardian consent (switch off by default), nominee, legal-order intake (#80) | `tests/test_dpdp.py` | PARTIALLY COMPLETE: consent switch **off**, mobile screens (#107) |
| ITR-3(2) | No grievance SLA tracking | S1 | Speak Up SLA timers + Grievance Officer endpoint (#70) | `tests/test_grievance.py` | PARTIALLY COMPLETE: Grievance Officer page not published (Owner) |
| RBAC | Admin routes reachable by non-staff? | S0 | — | `validate_api.py`: 146 admin GET routes; anonymous and user 401/403, owner no 5xx | VERIFIED COMPLETE for GET routes (write routes not swept) |

## 2. Open

| ID | Finding | Sev | Pri | Owner | Next step | Status |
|---|---|---|---|---|---|---|
| E2EE-T1 | Server can swap public keys; no key-change warning or safety numbers | S1 | P1 | vibeloop1 | Sealed upgrade, vlq #54 | MISSING |
| E2EE-T3 | No forward secrecy; 1:1 text only; newest device only | S1 | P1 | vibeloop1 | vlq #54 | MISSING |
| E2EE-T4 | Web private key kept in localStorage | S2 | P2 | vibeloop2 | Non-extractable WebCrypto key, or no E2EE on web | MISSING |
| ID-PK | No passkeys/WebAuthn | S2 | P2 | dendo-ea | Design in IDENTITY doc | MISSING |
| ID-PHONE | No phone login or phone change | S2 | P2 | Owner → dendo-ea | Needs MSG91 SMS + DLT | BLOCKED |
| ID-ALERT | Account alerts: new-device sign-ins already pushed (`routes_security`, `security.newDeviceAlerts`) but left no in-app notice; repeated wrong 2FA codes alerted nobody | S2 | P2 | dendo-ea | **Fixed in this PR:** in-app notice on new device; 3 wrong 2FA codes within 1 h → push + notice (`MFA_ALERT_AFTER`) | VERIFIED COMPLETE (`tests/test_alerts_export.py`) |
| CSAM | No hash-matching provider; no reporting integration | S0 | P0 for launch | Owner | Choose a provider; counsel | BLOCKED |
| BOT | No CAPTCHA or bot detection on sign-up | S2 | P2 | dendo-01 → vibeloop2 (app solver) | Proof-of-work challenge + honeypot + throwaway-email block, admin switch `security.signupBotCheck` (default off until the app solves it) — **PR #257** | PARTIALLY COMPLETE (server tested `tests/test_botcheck.py`; app solver pending; switch off) |
| RET | Retention policy is dry-run only (no scheduled deletion) | S2 | P2 | vibeloop1 | Scheduled retention purge + DSAR due dates (#204, merged; `retention_loop`, policy.scheduled) | VERIFIED COMPLETE (`tests/test_ent_gov.py`) |
| EXPORT | Export omitted money/KYC, ads, location and add-on data | S2 | P2 | dendo-ea | **Fixed in this PR:** `/me/export` → `otherData` holds every other user-linked table (new tables included automatically). Secret columns (hashes, `_enc`, tokens, keys, OTPs) never exported; 1,000 rows per table | VERIFIED COMPLETE (`tests/test_alerts_export.py`) |
| GUARD-RACE | Guardian-consent code: parallel wrong guesses lost updates and resends reset tries → many more than 5 guesses (DPDP s9 gate) | S2 | P1 | dendo-ea | Row lock on verify/request + 10 wrong codes per 24 h across resends (#220, merged) | VERIFIED COMPLETE (`tests/test_dpdp.py` parallel test) |
| SMTP-TLS | Email codes: the SMTP plug's TLS switch was read as text, so "on" skipped STARTTLS (login could go out in clear); the Admin test used STARTTLS on 465 | S2 | P1 | dendo-01 | One connect path, bool honoured, 465 = implicit TLS, fail closed (**PR #244**) | PARTIALLY COMPLETE (tested `tests/test_smtp_tls.py`; awaiting merge) |
| ARCHIVE | zip/docx/xlsx/pptx accepted with no traversal, bomb, symlink or nesting checks (HGV2-D4) | S1 | P1 | dendo-01 | Central-directory inspection before acceptance, audited refusal (**PR #253**) | PARTIALLY COMPLETE (tested `tests/test_archive_check.py`; awaiting merge) |
| SCAN-LINK | Scanner plug got a chat signature that can't open held media, so automatic scans could never fetch the file; scan started after a fixed 0.5 s, racing the commit | S2 | P2 | dendo-01 | Scanner-only signature + scan after commit (**PR #246**) | PARTIALLY COMPLETE (tested `tests/test_storage_s3.py`; awaiting merge) |
| S3-ERASE | With S3 media, erasure must not leave objects behind | S1 | P1 | dendo-01 | Objects (all versions when versioned) deleted with the account; failed deletes queued + retried; alert if stuck (**PR #246**) | PARTIALLY COMPLETE (tested; prod still on local disk) |
| DEVICE-LOGIN | New sign-in methods (device code, approve-by-push) must not open brute force / enumeration | S2 | P1 | dendo-ea | 5 wrong codes / 15 min lock across codes, same answer for unknown handles, secret-bound polling, audited (#231, merged) | VERIFIED COMPLETE (`tests/test_device_login.py`) |
| MODE-ESCALATE | Professional/organisation account types are privilege raises | S2 | P2 | dendo-01 | Adults only, verified org seat, fresh token / password / TOTP to raise, staff can only lower (**PR #254**) | PARTIALLY COMPLETE (tested `tests/test_account_mode.py`; awaiting merge) |
| LOAD-1 | Under overload, requests wait 30 s for a DB connection then fail 500/504 instead of being turned away quickly | S2 | P2 | dendo-01 | DB gates off the event loop, 5 s pool wait, 503 Retry-After (**PR #270**) | PARTIALLY COMPLETE (tested `tests/test_load_shed.py`, rerun 0 errors at 100 users; awaiting merge) |
| RBAC-WRITE | Admin write routes (POST/PUT/DELETE) not swept for role checks; only 146 GET routes were | S1 | P1 | dendo-01 | `tests/test_rbac_write_sweep.py`: all 212 admin write routes refuse anonymous + non-staff (**PR #270**) | PARTIALLY COMPLETE (passes; awaiting merge) |
| KV-RACE | Get-then-add on the kv table: two requests creating the same key at once → 500 (UniqueViolation), and per-user daily caps (guardian codes, email-change starts) could be passed by parallel first requests | S2 | P1 | dendo-01 | app/kvutil.py kv_put (INSERT … ON CONFLICT) / kv_lock (locked, created safely); applied in account modes, pro profile, org, services, Vibe Connect, staff scope/break-glass/custom roles, Shield, guardian consent, email change, recovery cool-down | PARTIALLY COMPLETE (race tests: 8 parallel guardian requests → exactly 5; parallel first saves → all 200; on branches #254 #277 #292 #308 #335 #358, hiring, task/kv-race-trust-dendo-01; other lanes informed) |
| CODE-RACE | Scoped single-use codes: parallel wrong guesses on a new target → 500 on the fail-counter insert | S3 | P2 | dendo-01 | Savepoint + locked update (#281) | PARTIALLY COMPLETE (6 parallel redeemers → exactly 1 wins) |
| SUPPLY-IMG | Base images and Actions pinned by tag, not digest/SHA; no image scan | S2 | P2 | vibeloop1 | Digest pins + Trivy | MISSING |
| SECRETS | Where MASTER_KEY/.env backups live is undocumented | S1 | P1 | Owner/vibeloop1 | Write it down; offline copy | MISSING |
| LEDGER-2 | Razorpay webhook has no timestamp freshness window | S3 | P3 | vibeloop3 | Optional window | MISSING |
| LEDGER-5 | `mark_paid` doesn't compare the webhook amount with the order | S3 | P3 | vibeloop3 | Amount check | MISSING |
| LEDGER-10 | Adjustment threshold per request (split adjustments skip approval) | S2 | P2 | vibeloop3 | Per-creator rolling total | MISSING |
| LEDGER-14 | GST CSV not GSTR-1 importable | S2 | P2 | vibeloop3 | Invoice no. / SAC / credit note | MISSING |
| LEDGER-15 | CSV formula injection not guarded | S3 | P3 | vibeloop3 | Prefix `= + - @` | MISSING |
| PAGING | Alerts aren't delivered to a person | S1 | P1 | Owner/vibeloop1 | Choose a channel | MISSING |
| PROD-ENV | `ENV=dev`, demo OTP and a single host on staging; no production environment | S0 for launch | P0 | vibeloop1 + Owner | vlq #4, PRODUCTION_KEYS §5 | BLOCKED |
| CI | GitHub Actions billing-blocked, so no automatic test, scan or SBOM | S1 | P1 | Owner | Billing fixed; CI runs on every PR (vibeloop2 merges on green) | VERIFIED COMPLETE (PR checks) |

## 2a. Latest local scan (28 Nov 2026, `scripts/security-scan.sh`, develop + this branch)

| Scanner | Result |
|---|---|
| pip-audit (backend requirements) | 0 known vulnerabilities |
| bandit (Python SAST) | 0 high · 5 medium: 4 SQL-string warnings on purge/export/vitals queries, where identifiers come from model metadata or constants and the values are bound (annotated `nosec` with the reason); 1 `urlopen` in the S3 preflight, now restricted to https · 45 low |
| npm audit (production deps) | admin 0 · mobile 4 moderate, 0 high/critical |
| gitleaks (whole git history) | 0 possible secrets |
| Migrations vs models | 0 differences; full downgrade to empty and re-upgrade pass (`tests/test_migrations_roundtrip.py`, PR #376) |
| Personal-data inventory | 253 tables, 1,563 personal-looking columns, 23 high-sensitivity; creator KYC retention needs the owner's legal confirmation (docs/registers/DATA_INVENTORY.md) |

## 3. How to re-verify

`scripts/security-scan.sh` (deps, secrets, SAST) · `scripts/validate_api.py` (RBAC + locale) · `scripts/smoke_staging.py` (journeys incl. EXIF) ·
`pytest backend/tests/test_{sec1_settings,purge_all,recovery,hardening2,dpdp,grievance,ledger_audit,device_login,smtp_tls,archive_check,storage_s3,account_mode,botcheck}.py`.
The spec deliverable name SECURITY_AUDIT.md points here ([SECURITY_AUDIT.md](SECURITY_AUDIT.md)); this register stays the single source.
