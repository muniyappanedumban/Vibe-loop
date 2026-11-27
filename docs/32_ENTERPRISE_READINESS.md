# 32 · Enterprise readiness (India-first)

Owner request, 27 Nov 2026: make VibeLoop an enterprise-grade, India-first platform across ten areas. This page maps each area to
what already exists in the code, what is missing, and who does it. The open items are rows **ENT-01 … ENT-18** in
[MASTER_GAP_REGISTER.csv](MASTER_GAP_REGISTER.csv). Evidence was checked against the code on `develop` @ 0fdd767.

Owners: **vibeloop3** = backend + admin panel · **vibeloop2** = mobile app · **infra** = deploy/CI session (vibeloop1) · **owner** = decisions and accounts.

## Target architecture

```
VibeLoop mobile app (Android · iOS · 22 Indian languages)
        │  HTTPS (TLS/HSTS at the edge)
Secure API layer — auth (OTP, TOTP 2FA, sessions) · RBAC perm() on every admin route · rate limits
        │
  ┌─────────────┬───────────────┬──────────────────┬───────────────────────┐
  Core           Media           Money               Governance
  profiles, chat, uploads, filters, UPI, ledger, GST,   privacy, moderation,
  feed, discovery storage, video   reconciliation      grievance, compliance
        │
Data layer — Postgres (+replica, PITR) · Redis cache · job worker · object storage + CDN · backups · monitoring
        │
Enterprise admin panel — Owner/Super Admin · Operations · Finance · Moderation · Support · Marketing · Security · Analyst
```

## The ten areas

| # | Area | Already in place | Still missing (register row) |
|---|---|---|---|
| 1 | Security | Server-side RBAC matrix on every admin route; TOTP 2FA with recovery codes; Fernet encryption for secrets/PII; session list + revoke + token versioning; audit log; Redis rate limiting; TLS/HSTS at Caddy | Audit log not DB-enforced (ENT-01); staff MFA + granular roles default off (ENT-02); limiter fails open (ENT-03); no DB TLS (ENT-04) |
| 2 | Scalability | Prod compose (nginx, 3 API, pgbouncer, replica, Redis) and k8s HPA 3–60 written; Redis cache; DB pool; ~130 indexes | Jobs are threads in every API (ENT-05); p95 ~50 s at 80 readers (ENT-06); prod manifests not deployed (ENT-17) |
| 3 | Admin roles | owner, super_admin, ops_admin, moderator, finance_admin, support, security_admin, marketing_admin, analyst; editable matrix (owner only); maker-checker | Matrix only active when granular roles are on (ENT-02) |
| 4 | Money | Double-entry INR journal; creator ledger; nightly reconciliation; settlement auto-fetch; GST (CGST/SGST/IGST, invoices, report); signed + replay-safe webhooks; maker-checker; UPI method controls; transaction monitor | Live provider keys (ENT-18); GSTR-1 export columns (LEDGER-14) |
| 5 | Data governance | Self + staff data export; deletion with grace period; retention policies; guardian consent; data register | Consent/notice records (ENT-11); scheduled retention + DSAR due dates (ENT-12) |
| 6 | Reliability | /health live + ready; metrics + alert rules on the admin page; optional Sentry; nightly pg_dump; DR doc | /metrics + outbound alerts (ENT-09); off-host backups, PITR, measured RTO (ENT-10) |
| 7 | Media | Magic-byte checks, size caps, random names, hash blocklist, pluggable scanner, FFmpeg render worker, signed URLs, cleanup | Object storage + CDN (ENT-07); HLS + quotas (ENT-08) |
| 8 | Compliance | IT Rules timers (24 h / 15 d / 24 h intimate imagery / 36 h orders), grievance officer, monthly report; DPDP export/delete/guardian; GST; hosted card checkout (no card data stored); PAN/bank encrypted | Breach workflow (ENT-13); parental consent on for launch (ENT-14) |
| 9 | Quality | ~600 backend tests in CI; k6 load scripts; manual security scan; Dependabot | Scans in CI (ENT-15); admin/mobile tests, E2E in CI, device matrix (ENT-16) |
| 10 | Operations | Incidents model + page; runbooks; prod config guard | Prod environment, deploy approvals, image promotion, staging ENV (ENT-17) |

## Order of work

1. **P0, needs the owner/infra first:** production environment and deploy approvals (ENT-17), off-host backups and PITR (ENT-10), object storage and CDN (ENT-07), live payment keys (ENT-18).
2. **P1 backend/admin (vibeloop3), in this order:** ENT-01 audit log enforcement → ENT-02 secure defaults → ENT-03 limiter → ENT-05 job worker + heartbeats → ENT-09 /metrics + alert sink → ENT-11 consent records → ENT-12 scheduled retention + DSAR dates → ENT-13 breach workflow → ENT-06 capacity.
3. **P1 CI (infra):** ENT-15 security scans + CodeQL.
4. **P2:** ENT-04, ENT-08, ENT-16.

"Enterprise grade" here means each row ends with code, a test, an audit entry where staff act, and evidence in the register — not a claim.
Rough effort for the vibeloop3 P1 list: about 4–5 working days; the P0 infra items depend on AWS access and owner decisions.
