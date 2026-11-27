# Load test report

Status: 27 Nov 2026, develop @ 87e0f3c. Every number is from a run recorded here or in the cited document. Nothing is
estimated unless it says ESTIMATED.

## 1. Runs

| Run | Where | Status |
|---|---|---|
| A. Local, this report | MacBook (Apple M4, 10 cores, 16 GB). API: 4 uvicorn workers, `WORKER_MODE=off`, no Redis (memory rate limiter). Postgres 16 in Docker on the same Mac. The load generator also ran on the same Mac. | MEASURED, but a **regression check only, not a capacity number**: the generator, API and DB share CPUs |
| B. Staging k6, 26 Nov ([23_CAPACITY_LOAD_MODEL.md](23_CAPACITY_LOAD_MODEL.md) §2) | EC2 2 vCPU / 1.9 GB, 2 workers, Caddy + Postgres + Redis on one box | MEASURED |
| C. Production (AWS t3.large + RDS) | — | **BLOCKED**. Prod runs an older build. The owner must say "deploy", and vibeloop1's access (SSH IP, AWS sign-in) must be fixed first. |

## 2. Run A: mixed signed-in reads

Script: `scripts/load_local.py`. It is closed-loop: each virtual user sends its next request as soon as the last one answers.

- **Mix:** `/bootstrap`, `/feed?mode=fresh` (2×), `/conv`, `/notices`, `/me` (2×), all as the seeded demo user.
- **Duration:** 30 s per stage.

| Virtual users | Requests | Req/s | p50 ms | p95 ms | p99 ms | Errors |
|---|---|---|---|---|---|---|
| 10 | 4,181 | 139.2 | 78.6 | 131.5 | 160.4 | 0 |
| 25 | 7,371 | **244.8** | 102.1 | **173.4** | 207.5 | 0 |
| 50 | 4,020 | 131.6 | 240.5 | 1,193.8 | 2,078.2 | 0 |
| 100 | 2,000 | 38.7 | 812.1 | 4,796.6 | 32,303.1 | 47 (2.35 %) |

At 100 users, all 47 errors were client timeouts. In the server log they were 46 × 504 (30 s request cap) and 1 × 500,
caused by `QueuePool limit of size 10 overflow 20 reached, connection timed out, timeout 30.00`.

### One endpoint at a time, 50 users, 10 s each

| Endpoint | Req/s | p50 ms | p95 ms |
|---|---|---|---|
| `/me` | 205 | 222 | 463 |
| `/notices` | 221 | 210 | 406 |
| `/feed?mode=fresh` | 149 | 342 | 447 |
| `/bootstrap` | 105 | 461 | 856 |
| `/conv` | 101 | 493 | 739 |

## 3. Findings

- **LOAD-1 (S2, fixed in PR #262): overload is answered by queueing, not by shedding.** Past saturation, requests wait up to
  `POOL_TIMEOUT` (30 s) for a DB connection, and then the 30 s request cap answers 504. Throughput *falls* as load rises
  (245 → 39 req/s). The fix is to shed load early:
  - Set `POOL_TIMEOUT` to about 5 s.
  - Map SQLAlchemy `TimeoutError` to **503 + Retry-After**. The app already shows a "try again" state on 503.

  The run has to be repeated after the fix. Tracked in the security register.
- **LOAD-2: `/bootstrap` and `/conv` are the most expensive reads**, at about 2× the cost of `/me`. Both are on the cold-start
  path of every app open, so they are the first candidates for caching per user and for query review.
- **Healthy range (run A):** up to 25 concurrent users, p95 is under 200 ms with 0 errors. That meets the proposed p95 < 500 ms
  SLO with room to spare **on this machine**. The staging numbers in run B are lower: p95 400 ms at 10 readers, and 2.3 s at
  40/80. Those come from the 2-vCPU box, which is why production is sized larger.

## 4. Still to do (not claimed as done)

1. **Repeat on production hardware** with the generator on a separate machine (k6, `scripts/` scenarios in
   [SCALING.md](SCALING.md)). This is blocked on deploy and access.
2. **Add write paths and sockets**: posting, chat send, uploads, WebSocket fan-out. Run A only covers reads.
3. **Re-run after the LOAD-1 fix**, and record the overload behaviour (fast 503s, flat throughput).

## 5. After the LOAD-1 fix (PR #262), same script, same Mac

Cause found: the access/kill-switch/region gates and the presence update in middleware ran blocking DB queries on the event
loop. They now run in the thread pool, the pool wait is 5 s, and a pool timeout returns 503 + Retry-After.

The Mac was busy with other sessions during this run (load average ≈ 21, against ≈ 11 for run A). Throughput per stage is
**not** comparable with run A; errors and tail latency are.

| Virtual users | Req/s | p50 ms | p95 ms | p99 ms | Errors |
|---|---|---|---|---|---|
| 10 | 125.8 | 66.6 | 165.2 | 220.7 | 0 |
| 25 | 146.7 | 133.3 | 387.7 | 803.3 | 0 |
| 50 | 117.5 | 277.6 | 1,284.9 | 2,162.9 | 0 |
| 100 | 85.6 | 795.7 | 3,570.4 | 5,017.1 | **0 (was 47)** |

At 100 users: no 30 s timeouts (p99 5.0 s, was 32.3 s) and throughput held (85.6 req/s, was 38.7). The adopted p95 < 500 ms
target holds up to about 25 users on this shared machine. Prod-hardware numbers are still to come (§4).
