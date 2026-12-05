# 26 · Security, privacy and compliance

Status as of 26 Nov 2026, develop @ cd99712. This is the index for security, privacy and legal compliance. It checks
every claim against the code and links the detailed documents instead of repeating them.
Status words: IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / BLOCKED_EXTERNAL / UNKNOWN.

| Document | What it holds |
|---|---|
| [SECURITY.md](SECURITY.md) | Authentication, authorization, input limits, rate limits, webhooks, production config guard |
| [COMPLIANCE.md](COMPLIANCE.md) | IT Rules 2021 + DPDP Act 2023 + CERT-In map, row by row (arrives with PR #70 / #80) |
| [SECURITY_SCAN.md](SECURITY_SCAN.md) | Dependency, secret and SAST scan (`scripts/security-scan.sh`) and its findings |
| [19_HUSH_ENCRYPTION_THREAT_MODEL.md](19_HUSH_ENCRYPTION_THREAT_MODEL.md) | What chat encryption does and doesn't protect |
| [22_TRUST_SAFETY_OPERATIONS.md](22_TRUST_SAFETY_OPERATIONS.md) | Reporting, moderation, appeals, child safety |
| [18_MAPS_LOCATION_PRIVACY.md](18_MAPS_LOCATION_PRIVACY.md) | Location data |
| [27_RUNBOOKS_INCIDENT_RESPONSE.md](27_RUNBOOKS_INCIDENT_RESPONSE.md) | Incidents, breach deadlines, runbooks |
| [PRODUCTION_KEYS.md](PRODUCTION_KEYS.md) | Every secret, key and account for go-live (names only) |

## 1. Security controls: current state

SECURITY.md's "Not done yet" list was written before several features shipped. This table is the up-to-date view.

| Control | Evidence in code | Status |
|---|---|---|
| Passwords | PBKDF2-HMAC-SHA256, 310,000 iterations, 16-byte salt (`security.hash_password`) | IMPLEMENTED_NOT_VERIFIED |
| Login codes (OTP) | 6 digits, 5 min, HMAC-stored, 5 tries; no account enumeration; demo codes refused in prod | IMPLEMENTED_NOT_VERIFIED; real delivery BLOCKED_EXTERNAL (MSG91 + DLT) |
| Two-factor (TOTP) | Users can turn it on (`security.twoFactor`); the secret is Fernet-encrypted; recovery codes | IMPLEMENTED_NOT_VERIFIED. **Not mandatory for staff or owner: MISSING** |
| Sessions | Device sessions table, "your devices", revoke one or all (`security.sessionList`) | IMPLEMENTED_NOT_VERIFIED |
| Staff authorization | Role Matrix (9 roles × 13 areas), all admin routes permission-guarded (test asserts it); `security.granularRoles` | IMPLEMENTED_NOT_VERIFIED |
| Maker-checker (four eyes) | LS-2 for money actions (PR #52), off by default | PARTIAL |
| Secrets at rest | Provider keys, TOTP and KYC (PAN, bank, VPA) Fernet-encrypted with `MASTER_KEY` (`crypto_store.py`) | IMPLEMENTED_NOT_VERIFIED |
| Data at rest (DB, media disk) | Whatever the disk or RDS provides; staging is EC2 + Docker volume | UNKNOWN (no volume encryption evidence) |
| Transport | Caddy automatic HTTPS on staging. API headers: nosniff, `X-Frame-Options: DENY`, `no-referrer`, permissions-policy, `no-store` | PARTIAL. **No HSTS header found: MISSING** |
| Chat end-to-end encryption | 1:1 text only, no forward secrecy (doc 19) | PARTIAL |
| Upload safety | Hash blocklist; optional external scanner; uploads held when `safety.scanUploads` is on | PARTIAL (no scanner connected) |
| Image metadata (EXIF, GPS) stripping | No image re-encoding or EXIF code found | MISSING |
| Rate limits | Fixed per-bucket limits in `ratelimit.py`, Redis-backed when `REDIS_URL` is set | IMPLEMENTED_NOT_VERIFIED; not admin-tunable |
| Bot / CAPTCHA / WAF | None found | MISSING |
| Settings tampering | `PUT /settings` can no longer write server-owned keys (SEC-1, PR #76) | IMPLEMENTED_NOT_VERIFIED after merge |
| Dependency and secret scanning | `scripts/security-scan.sh` (PR #67); not in CI (Actions billing) | PARTIAL |
| Error tracking and alerts | ENT-2 observability (PR #66): metrics, crash intake, alert rules, optional Sentry | IMPLEMENTED_NOT_VERIFIED |
| Penetration test / external review | None | MISSING |

## 2. Personal data inventory

Data download and people who left (5 Dec 2026): the download (GET /me/export) keeps every row of the person's own, but where a row names somebody who is leaving or has left (a friend, a follower, the other side of a chat), that id is replaced with "(a person who left)" (routes_trust.export_other_tables, LEFT). Proof: tests/test_leaving_sweep.py slice 23.

| Data | Where (table / store) | Purpose | Retention | In export | Erased on delete |
|---|---|---|---|---|---|
| Account: email, handle, name, birth date (profile), country | `users` | Account, age gate | Until deletion | yes | yes (anonymised) |
| Posts, comments, media | `posts`, `comments`, media disk | Product | Until deleted or hidden; retention dry-run only | yes | hidden + detached |
| Chat messages | `chat_messages` (+ `enc` ciphertext) | Product | Until deleted | yes (chats) | stay with other members as "Deleted account" (RUNBOOK §5) |
| Location (Places, Orbit) | see doc 18 | Product | see doc 18 | see doc 18 | see doc 18 |
| Security events (IP masked) | `security_events` | Account safety | No purge rule | yes | **no** (the purge keeps an anonymised `users` row, so FK cascades never fire) |
| Devices / sessions | `auth_sessions`, `push_tokens`, `device_keys` | Sign-in, push, E2EE | Until revoked | yes (devices) | yes |
| KYC: legal name, PAN, bank, VPA (encrypted) | `creator_kyc` | Payouts | UNKNOWN (tax law: keep money records) | UNKNOWN | UNKNOWN |
| Payments, orders, ledger | money tables | Money, tax | Kept for tax law (RUNBOOK §5) | partial | kept |
| Analytics: active days, post views, usage minutes, search history | `active_days`, `post_views`, `usage_days`, `search_history` | Ranking, wellbeing, dashboards | No rule | yes (`activity` in /me/export) | **yes: all four erased** (F1 fixed; routes_trust PURGE_DELETE, proven by tests/test_dpdp.py, which erases a person and counts 0 rows in each, 5 Dec 2026) |
| Guardian consent, nominee | KV `guardian`, `settings.nominee` | DPDP s9 / s14 | Until deletion | yes (consent record) | yes (PR #80) |
| Audit log | `audit_log` | Accountability | No rule | no | no (by design) |

## 3. Findings to fix

| # | Finding | Owner suggestion |
|---|---|---|
| F1 | `routes_trust.purge_user` anonymises the `users` row instead of deleting it, so `ON DELETE CASCADE` never runs. Tables missing from `PURGE_DELETE` therefore survive erasure: `active_days`, `post_views`, `usage_days`, `search_history`, `security_events`, `status_views`, `wellbeing_prefs`, and probably other add-on tables (UNKNOWN: a full audit is needed). None of the analytics tables is in the data export. **FIXED** (PRIV-1): the four analytics tables and `security_events` are in `PURGE_DELETE`, and every other table that points at the person is cleared by `erase_steps` (all user foreign keys, not a hand list); `activity` is in the export. Proof: tests/test_dpdp.py (erasure leaves 0 rows in all five), checked 5 Dec 2026 on joined-c2 | dendo-ea |
| F2 | No HSTS on API and admin hosts | infra (Caddy `header Strict-Transport-Security`) |
| F3 | 2FA not mandatory for staff accounts | backend + admin |
| F4 | No EXIF/GPS stripping on uploaded photos, so posted photos may reveal home location | backend media pipeline |
| F5 | Retention policy is dry-run only; no scheduled retention deletion | backend |
| F6 | SECURITY.md "Not done yet" section is stale (see table above) | docs |
| F7 | No CSAM hash-matching provider and no mandatory-reporting path (doc 22 §5) | owner + counsel |

## 4. Compliance summary

The legal map is in [COMPLIANCE.md](COMPLIANCE.md). The items below are additions not covered there:

| Area | State |
|---|---|
| Card data (PCI DSS) | VibeLoop never sees card numbers: checkout runs on Razorpay / Cashfree pages. Scope is reduced to SAQ-A-like; UNKNOWN until the provider integration is reviewed |
| RBI payment aggregator rules | Covered by using licensed gateways; payouts via RazorpayX / Cashfree Payouts with a KYC gate (PR #54) |
| GST | Snapshots and invoices in progress (vlq #78, #72) |
| Google Play policies (UGC apps) | Report, block and in-app account deletion exist. UNKNOWN: a web account-deletion URL (Play requires one), and the Data safety form |
| Apple App Store | Parked (iOS not released) |
| Accessibility law (RPwD Act 2016 / GIGW for public bodies) | Not legally required for a private app today; see doc 25 |
