# Service level objectives: ADOPTED (27 Nov 2026)

These targets come from master spec §11. They were **adopted on 27 Nov 2026** by vibeloop1, under the decision authority the
owner delegated (V2 decisions, PR #240). Core availability is measured monthly, and the p95 target applies to core APIs at
the agreed load. Each row shows how the target is measured today, and whether the measurement exists yet.

| SLO | Target (adopted) | How it is measured | Measurement exists? | Current evidence |
|---|---|---|---|---|
| API availability | **99.9 %** per 30 days (≈ 43 min of downtime) | Share of requests that are not 5xx, plus external uptime checks of `/health` | Partly. `vl_5xx_last_hour` / `http_5xx` alert on `/metrics`. There is no external uptime monitor yet, and no paging (PAGING finding). | Not measured over 30 days (prod runs an old build) |
| API latency | **p95 < 500 ms** for signed-in reads | `vl_latency_p95_ms` (5 min window); `latency_p95` alert at 1.5 s | Yes, in-process | Local: p95 173 ms at 25 users. Staging: p95 400 ms at 10 readers, 2.3 s at 40/80 ([LOAD_TEST_REPORT.md](../LOAD_TEST_REPORT.md)) |
| App stability | **crash-free sessions ≥ 99.5 %** | Client crash reports (`/client-errors`, `client_crashes` alert) divided by sessions | Partly: crash count yes; crash-free *rate* needs a session count (Sentry release health, or our own) | Not measured |
| Data loss window (RPO) | **≤ 15 min** | Prod: RDS point-in-time recovery (5-min transaction-log granularity, 7-day retention) **plus** the nightly `pg_dump` to S3 | Yes for prod, by configuration (`provision_aws.py`: `BackupRetentionPeriod=7`) | Staging restore drill: RPO ≤ 24 h, so staging **does not** meet it (nightly dump only) |
| Recovery time (RTO) | **≤ 4 h** | Timed restore drill, from snapshot or PITR to a serving API | Staging drill only | Staging: restore in 7 s, RTO ≈ 5 min ([BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md)). Prod drill: **not done yet** |
| Media durability | Objects ≥ 11 nines; erasure ≤ 15 min | S3 + `media_storage` alert (stuck deletes > 15 min) | After PR #246 | Prod still on local disk |

## What's still needed to measure them

1. ~~Owner approves the targets~~: done, adopted 27 Nov 2026 (delegated to vibeloop1).
2. **Paging:** choose who gets woken (PAGING finding). An SLO nobody is told about isn't one.
3. **External uptime check** on `/health` from outside AWS.
4. **Prod restore drill** (PITR to a new instance), with the time recorded here.
5. **Load test on prod hardware** after the LOAD-1 fix.
6. **Error budget policy:** when the budget is spent, feature releases pause and reliability work goes first.
