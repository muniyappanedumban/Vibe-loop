# 29 · Release acceptance checklist (staging → production)

Tick only with evidence (link a PR, a log or a screenshot). Production needs **every** P0 line ticked.

## P0: must pass before any production release
- [ ] GitHub Actions restored. CI green on the release commit, and a signed APK built by CI with the release key (owner).
- [ ] Full backend suite, admin build and mobile tsc green on the exact release commit.
- [x] Every admin endpoint refuses non-staff (`test_admin_authz.py`).
- [x] Server-owned account state can't be changed by members (SEC-1, #76).
- [x] Photo EXIF/GPS stripped on upload (#91).
- [ ] Staff 2FA required in production (`security.staffMfaRequired`, owner decision; off on staging).
- [ ] Alert paging channel configured (email/SMS/Slack) for the alert rules in Admin → Vitals.
- [x] Backups nightly + pre-migration dumps + restore drill (RUNBOOK §4). [ ] Off-site copy (S3, owner).
- [ ] Production secrets set from `docs/PRODUCTION_KEYS.md` (names only in the repo). `ENV=prod` refuses to start without them.
- [ ] Payment provider live keys + webhook secrets, with the sandbox off (`SANDBOX_MONEY` refused in prod).
- [ ] MSG91 + DLT for OTP SMS, or email-only sign-in accepted.
- [ ] Legal review: DPDP, IT Rules 2021 grievance officer, ads/consumer, GST. Code is not certification (`docs/COMPLIANCE.md`).
- [ ] Independent security review before any public "end-to-end encrypted" claim (`docs/19_…`).

## P1: product
- [ ] Final screen-by-screen capture vs baseline reviewed (every Screen ID passes or has a listed defect).
- [ ] Staging APK smoke on a real Android phone (not only the emulator), Wi-Fi and mobile data.
- [ ] Accessibility pass (vlq #96).
- [ ] Public site: domain, `SITE_INDEX=1`, `SITE_URL`, Search Console + Bing verification, sitemap submitted.
- [ ] Orbit Map and Nearby privacy sign-off before switching `features.orbit` on.

## Go / no-go
Release owner: the owner. Rollback owner: on-call engineer (`30_DEPLOYMENT_ROLLBACK_PLAN.md`). Watch for 60 minutes
after deploy using Admin → Vitals alerts. Roll back on any high alert or a 5xx rate above 2%.
