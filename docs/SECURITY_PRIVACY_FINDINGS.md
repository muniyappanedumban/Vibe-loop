# Security & privacy findings — consolidated register

Status as of 27 Nov 2026, develop @ 0fdd767. One list of every security or privacy finding raised by the sessions so far, with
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
| BOT | No CAPTCHA or bot detection on sign-up | S2 | P2 | vibeloop1 | Add before public launch | MISSING |
| RET | Retention policy is dry-run only (no scheduled deletion) | S2 | P2 | dendo-ea | Scheduled retention jobs per DATA_GOVERNANCE | MISSING |
| EXPORT | Export omitted money/KYC, ads, location and add-on data | S2 | P2 | dendo-ea | **Fixed in this PR:** `/me/export` → `otherData` holds every other user-linked table (new tables included automatically). Secret columns (hashes, `_enc`, tokens, keys, OTPs) never exported; 1,000 rows per table | VERIFIED COMPLETE (`tests/test_alerts_export.py`) |
| SUPPLY-IMG | Base images and Actions pinned by tag, not digest/SHA; no image scan | S2 | P2 | vibeloop1 | Digest pins + Trivy | MISSING |
| SECRETS | Where MASTER_KEY/.env backups live is undocumented | S1 | P1 | Owner/vibeloop1 | Write it down; offline copy | MISSING |
| LEDGER-2 | Razorpay webhook has no timestamp freshness window | S3 | P3 | vibeloop3 | Optional window | MISSING |
| LEDGER-5 | `mark_paid` doesn't compare the webhook amount with the order | S3 | P3 | vibeloop3 | Amount check | MISSING |
| LEDGER-10 | Adjustment threshold per request (split adjustments skip approval) | S2 | P2 | vibeloop3 | Per-creator rolling total | MISSING |
| LEDGER-14 | GST CSV not GSTR-1 importable | S2 | P2 | vibeloop3 | Invoice no. / SAC / credit note | MISSING |
| LEDGER-15 | CSV formula injection not guarded | S3 | P3 | vibeloop3 | Prefix `= + - @` | MISSING |
| PAGING | Alerts aren't delivered to a person | S1 | P1 | Owner/vibeloop1 | Choose a channel | MISSING |
| PROD-ENV | `ENV=dev`, demo OTP and a single host on staging; no production environment | S0 for launch | P0 | vibeloop1 + Owner | vlq #4, PRODUCTION_KEYS §5 | BLOCKED |
| CI | GitHub Actions billing-blocked, so no automatic test, scan or SBOM | S1 | P1 | Owner | Fix billing | BLOCKED |

## 3. How to re-verify

`scripts/security-scan.sh` (deps, secrets, SAST) · `scripts/validate_api.py` (RBAC + locale) · `scripts/smoke_staging.py` (journeys incl. EXIF) ·
`pytest backend/tests/test_{sec1_settings,purge_all,recovery,hardening2,dpdp,grievance,ledger_audit}.py`.
