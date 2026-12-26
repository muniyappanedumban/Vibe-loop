# Backup and recovery

Status as of 27 Nov 2026, develop @ 4017456

Full detail: [RELIABILITY_AND_DISASTER_RECOVERY.md](../RELIABILITY_AND_DISASTER_RECOVERY.md), [RUNBOOK.md §4](../RUNBOOK.md), [27_RUNBOOKS_INCIDENT_RESPONSE.md](../27_RUNBOOKS_INCIDENT_RESPONSE.md).

| Item | Fact | Status |
|---|---|---|
| Staging nightly DB backup | `deploy/staging/backup.sh`: `pg_dump -Fc` plus a `.sha256` file, kept 14 days (`KEEP_DAYS`), on the `db-backups` volume of the same host | VERIFIED COMPLETE |
| Staging restore drill (26 Nov) | Restore ok in 7 s; RPO ≤ 24 h, RTO ≈ 5 min (RUNBOOK §4) | VERIFIED COMPLETE |
| Local-copy restore drill (27 Nov, 00:57–01:05 UTC) | `restore-test.sh` checked the SHA-256 (a wrong hash stopped it with exit 3); restore ok (users=22 posts=9 messages=14, schema e7a1c5d9f3b6); app booted and `/health/ready`, sign-in and `/feed` returned 200; 7.4 s end to end (RELIABILITY §6) | PARTIALLY COMPLETE (procedure verified; off-box and media never drilled) |
| Practice of a release (16 Dec 2026, one Mac, made-up people, release 22 at 92ad50a9d to ca89c6274) | `scripts/ops/practice-release.sh origin/main`: copy made and read to its end 11 s; checksum, restore into an empty database and all 395 tables compared 46 s; new migrations on the copy 12 s; `after_restore --check` 46 s; new server answers 59 s. Way back with the code only 45 s (people can still join and write), from the copy 62 s. The database was tiny (1 MB): these times say nothing about the live server | PASSED here; never practised on the live server's data or machine |
| Production (from its setup files, not checked on the account) | RDS: 7 days, any minute. Nightly dump to S3: 35 days, encrypted by S3. Steps to come back: `deploy/production/README.md` | Written, never practised on production |
| Photos and videos (production) | One copy in S3, no old versions: a file deleted by mistake is gone | OWNER DECISION |
| Photos and videos (staging) | Not backed up | MISSING |
| Keys of `.env` (production) | Secrets Manager and the owner's private keys folder; in no backup | Written in the README, not checked |
| Is each key kept outside the server too? | Admin, System health, "Keys of the backups" (`backupKeyCheck`, OFF): the owner notes the day for `MASTER_KEY`, the server's `.env` and the key of the second copy; due again after 180 days. No key is ever typed or shown | Built, waits for the owner |
| After a restore | `python -m app.after_restore` erases again who was erased since, and stops what went out already; background jobs wait for it | Built, tests queued |
