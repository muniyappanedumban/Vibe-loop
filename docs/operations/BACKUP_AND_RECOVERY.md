# Backup and recovery

Status as of 27 Nov 2026, develop @ 4017456

Full detail: [RELIABILITY_AND_DISASTER_RECOVERY.md](../RELIABILITY_AND_DISASTER_RECOVERY.md), [RUNBOOK.md §4](../RUNBOOK.md), [27_RUNBOOKS_INCIDENT_RESPONSE.md](../27_RUNBOOKS_INCIDENT_RESPONSE.md).

| Item | Fact | Status |
|---|---|---|
| Staging nightly DB backup | `deploy/staging/backup.sh`: `pg_dump -Fc` plus a `.sha256` file, kept 14 days (`KEEP_DAYS`), on the `db-backups` volume of the same host | VERIFIED COMPLETE |
| Staging restore drill (26 Nov) | Restore ok in 7 s; RPO ≤ 24 h, RTO ≈ 5 min (RUNBOOK §4) | VERIFIED COMPLETE |
| Local-copy restore drill (27 Nov, 00:57–01:05 UTC) | `restore-test.sh` checked the SHA-256 (a wrong hash stopped it with exit 3); restore ok (users=22 posts=9 messages=14, schema e7a1c5d9f3b6); app booted and `/health/ready`, sign-in and `/feed` returned 200; 7.4 s end to end (RELIABILITY §6) | PARTIALLY COMPLETE (procedure verified; off-box and media never drilled) |
| Off-box copy (S3) and EBS snapshots | Code supports `aws s3 cp` when `S3_URI` is set, but nothing is configured | BLOCKED (AWS access, R-04) |
| Media volume backup | Not backed up | MISSING |
| Secrets (`.env`, `MASTER_KEY`) backup | Location UNKNOWN | MISSING |
| Host-rebuild runbook | None | MISSING |
