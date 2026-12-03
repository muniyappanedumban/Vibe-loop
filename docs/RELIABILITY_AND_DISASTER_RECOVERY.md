# Reliability and disaster recovery

Status as of 27 Nov 2026, develop @ 9b249c4

This page brings the reliability facts together and links to the source docs instead of copying them. Status words:
**VERIFIED COMPLETE** / **PARTIAL** / **MISSING** / **BROKEN** / **BLOCKED**, each with evidence. **UNKNOWN** means it
could not be checked from the repo. Nothing here was checked against the live staging server; it is read from code and docs.

Sources: [RUNBOOK.md §4](RUNBOOK.md), [SCALING.md](SCALING.md), [23_CAPACITY_LOAD_MODEL.md](23_CAPACITY_LOAD_MODEL.md),
[30_DEPLOYMENT_ROLLBACK_PLAN.md](30_DEPLOYMENT_ROLLBACK_PLAN.md), [27_RUNBOOKS_INCIDENT_RESPONSE.md](27_RUNBOOKS_INCIDENT_RESPONSE.md),
`deploy/staging/docker-compose.yml`, `deploy/staging/backup.sh`, `scripts/ops/backup-db.sh`, `scripts/ops/restore-test.sh`,
`backend/app/observability.py`, `backend/app/main.py`. Risk ids refer to [ENTERPRISE_RISK_REGISTER.csv](ENTERPRISE_RISK_REGISTER.csv).

## 1. Staging topology and single points of failure

`deploy/staging/docker-compose.yml` runs every service on **one EC2 host** (AWS Mumbai, see
[23_CAPACITY_LOAD_MODEL.md §1](23_CAPACITY_LOAD_MODEL.md)): `caddy` (TLS + routing), `web` (landing), `api`
(gunicorn, `WEB_CONCURRENCY: "2"`), `turn` (coturn), `db` (postgres:16-alpine), `backup`, `redis` (redis:7.4-alpine).
All have `restart: unless-stopped`; `db` and `redis` have healthchecks; `api` waits for both to be healthy.

| SPOF | Where | What fails | Status |
|---|---|---|---|
| The EC2 host / its EBS volume | whole compose file | Everything: API, admin, web, DB, media, backups, TURN | **MISSING** redundancy (R-16). Production plan only: [SCALING.md §4](SCALING.md) |
| Postgres | `db` service, named volume `pg` | All reads and writes; `/health/ready` returns 503 | **MISSING** replica / PITR. Single primary ([SCALING.md §5](SCALING.md)) |
| Media | `api` volume `media:/var/lib/vibeloop/media` (`MEDIA_DIR`) | Uploaded photos/video lost with the volume | **MISSING** backup: no snapshots on staging ([RUNBOOK.md §4](RUNBOOK.md) "Gaps") |
| Backups | volume `db-backups` on the same host | Backups lost with the host | **BLOCKED** off-box copy (S3 access, R-04) |
| Redis | `redis` service, no volume | Degraded, not down: limiter, fan-out and cache fail open (comment in `main.py` `health_ready`) | **PARTIAL**: fail-open by design; no persistence |
| Background loops | threads in `main.py` `lifespan` | Purge, addons, render, schedule, risk, subs, recon stop if the api process dies; they run per worker process | **PARTIAL**: no separate worker, no liveness signal per loop (UNKNOWN whether duplicate runs across 2 workers are guarded) |
| Push queue | in-process `push.POOL` | Queued pushes dropped on crash; shutdown waits ≤ 10 s (`main.py` lifespan) | **PARTIAL** ([SCALING.md §5](SCALING.md) "lossy on crash") |
| Caddy / TLS | `caddy-data` volume | No HTTPS until restarted; certs re-issued if volume lost | **PARTIAL**: restart policy only |
| Deploy path | GitHub Actions `deploy-staging.yml` | CI blocked by billing; deploys done by hand | **BLOCKED** (R-15) |

## 2. Backups

| Item | Staging (what runs today) | k8s / production target |
|---|---|---|
| Script | `deploy/staging/backup.sh` in the `backup` container | `scripts/ops/backup-db.sh` via `deploy/k8s/backup-cronjob.yaml` ([RUNBOOK.md §4](RUNBOOK.md)) |
| What | `pg_dump -Fc` of the `vibeloop` DB only | `pg_dump` custom format + SHA-256 file |
| How often | every `EVERY_SEC` (default 86400 s = daily) from container start; plus `vibeloop-predeploy-*` dump before deploys with migrations ([30_DEPLOYMENT_ROLLBACK_PLAN.md](30_DEPLOYMENT_ROLLBACK_PLAN.md)) | nightly cron |
| Retention | `KEEP_DAYS` default 7 | 14 days |
| Where | `db-backups` volume, same host | local dir, optional `S3_URI` copy |
| Off-box | **BLOCKED**: no S3 copy | **PARTIAL**: code exists (`aws s3 cp` when `S3_URI` set), not configured |
| Integrity | no checksum written by `backup.sh` | `.sha256` written; `restore-test.sh` checks it |
| Media | **MISSING** | provider snapshots advised ([RUNBOOK.md §4](RUNBOOK.md)), not in repo |
| Secrets (`MASTER_KEY`, `JWT_SECRET`, …) | **UNKNOWN** where the `.env` is backed up. Losing `MASTER_KEY` makes encrypted Plugs keys unreadable (`backend/app/crypto_store.py`) | UNKNOWN |
| Monitoring | `backup_age` alert (> 26 h or missing), `backend/app/observability.py` `alerts()` | same |
| Restore test | Drills: 26 Nov passed in 7 s ([RUNBOOK.md §4](RUNBOOK.md) "Staging drill"); 2 Dec (R88) seeded DB 735 KB: dump 2 s, `restore-test.sh` OK in 16 s on macOS and 15 s inside the postgres container, all counts + schema b78c0e1d2f3a equal; a wrong digest still exits 3 | weekly `restore-test.sh` (UNKNOWN whether scheduled) |

Note the mismatch: RUNBOOK §4 says "kept 14 days", but the staging `backup.sh` keeps 7. Both are correct for their target;
the runbook should say which one it means.

**Backup status overall: PARTIAL.** Dumps are taken and restores are proven (26 Nov, 2 Dec), but they sit on the same disk as the data (off-box copy = owner decision).

**Restore-script fix (2 Dec, 445b18ffe):** `restore-test.sh` used `shasum`, which the postgres image lacks, so inside the backup container it reported a FALSE "CHECKSUM MISMATCH". It now uses `sha256sum` when present and `shasum` otherwise. Restore time scales with data size: measure on the real database before stating an RTO.

## 3. Detection

- Health: `GET /health`, `/health/live` (process only), `GET /health/ready` (DB check; Redis reported as degraded, not
  unready) in `backend/app/main.py`.
- Alerts (`backend/app/observability.py` `alerts()`, table in [27_RUNBOOKS_INCIDENT_RESPONSE.md](27_RUNBOOKS_INCIDENT_RESPONSE.md)):
  `http_5xx`, `latency_p95`, `client_crashes`, `push_failures`, `backup_age`.
- Errors: ring of last 200 errors; Sentry only when `SENTRY_DSN` is set (UNKNOWN whether set on staging).
- **Paging: MISSING.** Alerts show only in Admin → Vitals / Observability ([27 "Known differences and gaps"](27_RUNBOOKS_INCIDENT_RESPONSE.md)). No uptime check from outside the host is in the repo.

## 4. Failure modes

| Component | Impact | Detection | Recovery | Status |
|---|---|---|---|---|
| EC2 host lost / terminated | Total outage; DB, media and backups gone | None outside the host (no external probe) | Rebuild host from repo + `.env`; no off-box data to restore | **MISSING** (no off-box backup, no runbook for rebuild) |
| EBS volume corruption | DB + media + backups at risk together | Postgres errors → `http_5xx`; `/health/ready` 503 | Restore from dump if the backup volume survives | **PARTIAL** |
| Postgres container crash | All API calls fail | `/health/ready` db=down; `http_5xx` | `restart: unless-stopped`; compose healthcheck | **PARTIAL** (auto-restart only) |
| Bad data / accidental delete | Data loss up to last dump | Manual | [RUNBOOK.md §4](RUNBOOK.md) "Real restore" | **VERIFIED COMPLETE** for the restore steps (drill 26 Nov); RPO ≤ 24 h |
| Bad migration on deploy | API won't start | `/health/ready` not green in 5 min | `alembic downgrade` or predeploy dump ([30](30_DEPLOYMENT_ROLLBACK_PLAN.md)) | **PARTIAL** (process documented; rollback not drilled per evidence found) |
| Bad code deploy | Errors / regressions | `http_5xx`, smoke checks | `git reset --hard <good sha>` + compose up ([30](30_DEPLOYMENT_ROLLBACK_PLAN.md)) | **PARTIAL** |
| Redis down | Rate limiting, cross-worker fan-out and cache degrade; no outage | `/health/ready` reports Redis state | `restart: unless-stopped`; fail-open | **PARTIAL** |
| Media volume lost | All uploads gone | Broken images (no alert) | None | **MISSING** |
| API overload | Slow / 5xx | `latency_p95`, `http_5xx` | Scale workers; limits in [23](23_CAPACITY_LOAD_MODEL.md), [SCALING.md §2b](SCALING.md) | **PARTIAL** (single host ceiling) |
| Backup job stops | RPO grows silently | `backup_age` alert (admin only) | Restart `backup` container | **PARTIAL** (no paging) |
| TLS / Caddy failure | Site unreachable over HTTPS | None outside host | Restart caddy | **PARTIAL** |
| TURN unreachable | Calls fail on mobile data | None | Open AWS ports (R-02) | **BLOCKED** |
| Background loop dies (thread exception) | Purge / renewals / recon / scheduled posts stop | UNKNOWN (no per-loop heartbeat found) | Restart api | **UNKNOWN** |
| `MASTER_KEY` lost | Stored provider keys unreadable | Plugs calls fail | Re-enter every Plugs key ([SECURITY.md](SECURITY.md)) | **PARTIAL** |
| `JWT_SECRET` leaked | Session forgery | None | Rotate → everyone signed out ([27](27_RUNBOOKS_INCIDENT_RESPONSE.md)) | **PARTIAL** (manual) |
| AWS region outage (Mumbai) | Total outage | None | None | **MISSING** (single region; [SCALING.md §4](SCALING.md) item 8 is future) |
| Nobody watching at night | Outage lasts until someone looks | — | — | **MISSING** paging / on-call (R-14) |

## 5. SLOs, RPO and RTO — PROPOSED (not committed)

These are **PROPOSED** targets for discussion. Nobody has agreed to them and nothing measures them yet.

| Target | Staging (PROPOSED) | Production (PROPOSED) | Rationale |
|---|---|---|---|
| Availability SLO | 99.0 % / month | 99.9 % / month | Staging is one host with no paging; 99.0 % allows ~7 h/month. 99.9 % needs multi-node + managed DB ([SCALING.md §4](SCALING.md)) |
| Latency SLO | p95 < 1.5 s over 5 min | p95 < 500 ms for core reads | Staging matches the existing `latency_p95` alert; production figure needs k6 evidence ([23 §6](23_CAPACITY_LOAD_MODEL.md)) |
| Error SLO | 5xx < 2 % over 5 min | 5xx < 0.5 % | Staging matches the `http_5xx` alert |
| RPO (database) | ≤ 24 h | ≤ 5 min | Staging = nightly dump interval ([RUNBOOK.md §4](RUNBOOK.md)); production needs WAL/PITR (managed DB) |
| RPO (media) | none (no backup) | ≤ 24 h | Today any media loss is total; object storage with versioning would fix it |
| RTO (DB restore, host intact) | ≈ 5 min | ≤ 30 min | Measured: drill restore 7 s at 0.6 MB; RUNBOOK estimates ≈ 5 min end to end. Grows with size |
| RTO (host lost) | UNKNOWN (not drilled; and no off-box data) | ≤ 4 h | Needs off-box backup + written rebuild steps first |

## 6. Restore drill — local copy (26/27 Nov)

The 26 Nov drill on staging is recorded in [RUNBOOK.md §4](RUNBOOK.md) "Staging drill" (restore ok, 7 s). This section is for
the local-copy drill (restoring a staging dump onto a local machine, which also proves the dump is usable off the host).

- Date / time (UTC): 2026-11-27 00:57–01:05 UTC (06:27–06:35 IST)
- Operator: dendo-ea (Claude session), on the owner's Mac
- Dump file and size: `vibeloop-20261127T005743Z.dump`, 784,252 bytes (custom format, compress 9), plus `.sha256`
- How it was copied off the host: Not applicable: a **local copy**, not staging. A throwaway Postgres 16 container (tmpfs) was migrated to head `e7a1c5d9f3b6` and seeded with demo data (22 users), then dumped with `scripts/ops/backup-db.sh`. No staging data was touched
- Checksum checked: Yes. `restore-test.sh` verified the SHA-256. A negative test with a wrong `.sha256` stopped with `CHECKSUM MISMATCH` (exit 3) before restoring
- Restore command used: `scripts/ops/restore-test.sh` (throwaway DB, then dropped), then a manual `pg_restore --no-owner --no-privileges --exit-on-error` into `drill_restored`
- `restore-test.sh` output (users / posts / messages / schema): `restore ok: … users=22 posts=9 messages=14 schema=e7a1c5d9f3b6`
- `alembic upgrade head` result: `alembic upgrade head` was a no-op; `alembic current` = `e7a1c5d9f3b6 (head)`. The app then booted on the restored DB: `/health/ready` 200, demo sign-in 200, `/feed` 200
- Time taken (restore / end to end): backup ≈ 1 s; restore-test ≈ 2 s; end to end (restore + migrate + app boot + 3 checks) 7.4 s at this data size
- Measured RPO / RTO: Not measurable locally. The drill proves the procedure, not staging's numbers. Staging RPO and RTO are in RUNBOOK §4 (26 Nov drill: RPO ≤ 24 h, RTO ≈ 5 min)
- Problems found: None in the procedure. Gaps that remain: no off-box copy, the media volume isn't backed up, and the location of the secrets backup is UNKNOWN
- Status (VERIFIED COMPLETE / PARTIAL / BROKEN): PARTIAL. The procedure is VERIFIED on a local copy, but off-box and media restore were never drilled

## 7. Gaps to close, in order

1. Off-box DB backups (S3 + `S3_URI`) and EBS snapshots incl. media — BLOCKED on AWS access (R-04).
2. Paging and on-call rota (R-14); an external uptime probe on `/health/ready`.
3. Store a copy of `.env` secrets (esp. `MASTER_KEY`) in a secrets manager, separate from the host (R-ENT-05).
4. Schedule the weekly `restore-test.sh` on staging; write a host-rebuild runbook and drill it.
5. Production topology from [SCALING.md §4](SCALING.md): managed Postgres with PITR, object storage for media, more than one API node.

## QA case A1 — video keeps its audio after the metadata strip (staging, 27 Nov 2026 ~06:20 IST)

From [REEL_AUDIO_ROOT_CAUSE.md](REEL_AUDIO_ROOT_CAUSE.md) (PR #121). A 3 s test MP4 (H.264 + AAC 440 Hz, with `title` and
`location=+12.9716+077.5946/` tags) was uploaded to **staging @ 9b249c4** as the demo user, through both paths. Each was downloaded back
and checked with `ffprobe -show_entries stream=codec_type,codec_name,duration:format_tags`:

| Path | Streams after upload | Metadata | Result |
|---|---|---|---|
| `POST /media` (direct) | h264 video 3.0 s + **aac audio 3.0 s** | `title` and `location` removed (encoder `Lavf61.7.103` = server ffmpeg remux) | **PASS** |
| `POST /uploads` → chunk → complete (resumable) | h264 video 3.0 s + **aac audio 3.0 s** | `title` and `location` removed | **PASS** |

The audio stream survives `media_privacy.strip_file` (`-map 0 -map_metadata -1 -c copy`), so A1 = **VERIFIED COMPLETE**.
It wasn't checked whether audio survives the render worker's trim/speed re-encode (`render.py`); that would be a separate case.
The two test videos stay on staging: there is no media delete API.

## 7. DR drill at size + migration rollback (28 Nov, EM-24-032)

`scripts/ops/dr_drill.py` on a throwaway local Postgres 16 (it refuses anything but a local throwaway server, and port 5432). Steps: migrate → fill →
`pg_dump -Fc` → `restore-test.sh` (checksum, restore into a fresh DB, sanity counts) → `alembic downgrade -1` + `upgrade head`.

| Size | DB | Dump | Backup | Restore (RTO, host intact) | Migration rollback (down 1, up) | Data kept |
|---|---|---|---|---|---|---|
| 20k users, 100k posts | 65 MB | 2.5 MB | 1.4 s | 8.7 s | 3.7 s (d2a4b6c8e0f1 → c1f3a5b7d9e2 → head) | yes |
| 100k users, 1M posts | 426 MB | 16 MB | 2.6 s | 12.9 s | 4.3 s | yes |

- Restore time grows slowly with size (8.7 s → 12.9 s for 6.5× the data) on a laptop SSD; a real host will differ, so run the
  drill on the production-sized host before launch and record that number here.
- "Bad migration on deploy" rollback is now **drilled** for the newest migration (row counts unchanged). Older migrations are
  covered by dendo-01's migration round-trip CI job.
- Still not drilled: host lost (needs off-box backup + rebuild steps) and media restore (no media backup yet).
