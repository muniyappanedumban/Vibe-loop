# 27 · Runbooks and incident response (index)

Status as of 26 Nov 2026, develop @ cd99712. This page only points to the procedures; it doesn't copy them. Fix a procedure in its own file.

| You need to… | Go to |
|---|---|
| Rate severity and run any incident | [RUNBOOK.md §1–2](RUNBOOK.md) (severity table, "Every incident") |
| Handle child-safety content, account takeover, a spam wave, a bad deploy, an outage | [RUNBOOK.md §3 Playbooks](RUNBOOK.md) |
| Back up, restore, or check RPO/RTO | [RUNBOOK.md §4 Backups](RUNBOOK.md) (staging drill 26 Nov: restore ok in 7 s, RPO ≤ 24 h, RTO ≈ 5 min) |
| Handle a deletion or data request | [RUNBOOK.md §5 Privacy requests](RUNBOOK.md) |
| Meet legal deadlines (CERT-In 6 h, DPDP breach notice, 36 h court/government order, 72 h information request) and use the notice templates | [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) (arrives with PR #80) |
| Handle a grievance or legal order queue | [22_TRUST_SAFETY_OPERATIONS.md](22_TRUST_SAFETY_OPERATIONS.md), [COMPLIANCE.md](COMPLIANCE.md) |
| Deploy staging or build the APK without GitHub Actions | [deploy/staging/README.md](../deploy/staging/README.md) |
| Handle capacity or slow-API problems | [SCALING.md](SCALING.md) (§2b measured on staging, §5 hard limits) |
| Rotate a secret or key | [PRODUCTION_KEYS.md](PRODUCTION_KEYS.md) (what each secret affects). Rotation is manual: rotating `JWT_SECRET` signs everyone out, and rotating `MASTER_KEY` means re-entering every Plugs key ([SECURITY.md](SECURITY.md) known gaps) |
| Run a security scan | [SECURITY_SCAN.md](SECURITY_SCAN.md) |

## Alerts → runbook

Alert rules come from `backend/app/observability.alerts` and show in Admin → Vitals / Observability (`GET /admin/observability`).

| Alert key | Fires when | Severity | Runbook |
|---|---|---|---|
| `http_5xx` | ≥ 50 requests in 5 min and > 2 % are 5xx | high | RUNBOOK §3 Bad deploy / Outage |
| `latency_p95` | p95 > 1.5 s over 5 min | medium | SCALING §2b |
| `client_crashes` | ≥ 20 client crash reports in 15 min | medium | RUNBOOK §2 |
| `push_failures` | ≥ 20 pushes in 24 h and > 5 % fail | low | Admin → Push |
| `backup_age` | Newest backup older than 26 h, or missing | high | RUNBOOK §4 |

Auto-opened incidents (`routes_trust.incident`): a blocklisted-file upload (critical), a scanner child-safety flag (critical), mass messaging ≥ 3× the bulk threshold (medium).

## Known differences and gaps

- RUNBOOK §3 "Bad deploy" uses `kubectl rollout undo` (the k8s target). **Staging runs Docker Compose on EC2.** Roll back staging with deploy/staging/README.md §2 "Rollback": `git reset --hard <previous sha>` on the server, then `docker compose … up -d --build`. If a migration has to be undone, run `alembic downgrade <rev>` first.
- Alerts are shown in the admin only. **No paging (SMS, phone, Slack, email) is wired up: MISSING.** Someone has to look. The exception is Sentry's own alerting, if `SENTRY_DSN` is set and alerts are configured in Sentry.
- On-call rota, escalation phone numbers and the counsel contact: **UNKNOWN** (owner decision). Fill in INCIDENT_RESPONSE.md "Roles".
- Off-box backups (S3) are BLOCKED_EXTERNAL until the AWS connector is re-authorised (RUNBOOK §4 "Gaps").
- 180-day log retention for CERT-In isn't configured on staging (INCIDENT_RESPONSE.md "Log retention").
