# 23 · Capacity and load model

Status as of 26 Nov 2026, develop @ c8b5174. Built only from the measured runs in [`SCALING.md`](SCALING.md) §2 and §2b,
`deploy/gunicorn.conf.py`, `backend/app/db.py`, `backend/app/config.py`, `backend/app/ratelimit.py` and
`deploy/staging/docker-compose.yml`. Raw tables stay in `SCALING.md`; this doc derives limits from them.

Every number is labelled:

- **MEASURED**: from a recorded test run.
- **ESTIMATED**: derived by a formula shown here, or a planning figure already marked as an estimate in `SCALING.md` §3.
- **UNKNOWN**: not measured and cannot be derived.

## 1. Staging host

| Item | Value | Label | Source |
|---|---|---|---|
| Host | EC2, 2 vCPU, 1.9 GB RAM | MEASURED (as documented) | `SCALING.md` §2b |
| Instance type name | not recorded | UNKNOWN | — |
| Layout | Caddy → gunicorn → Postgres 16 + Redis, all on one box; coturn also on it | config | `deploy/staging/docker-compose.yml` |
| Gunicorn workers | 2 (`WEB_CONCURRENCY: "2"`) | config | `deploy/staging/docker-compose.yml` |
| Worker class | `uvicorn.workers.UvicornWorker` | config | `deploy/gunicorn.conf.py` |
| Default workers if unset | `min(2 × CPUs + 1, 8)`; the image sets 4 | config | `deploy/gunicorn.conf.py`, `deploy/Dockerfile` |

## 2. Measured results (summary)

| Run | Result | Label |
|---|---|---|
| Laptop, `SCALING.md` §2 | ≈ 440 HTTP req/s aggregate, 0 errors; generator on the same machine | MEASURED, but **not** a capacity number (`SCALING.md` says so) |
| Staging k6, 10 readers / 20 sockets | 18.3 req/s, p95 400 ms, 0.25 % errors (OTP 429 by design) | MEASURED |
| Staging k6, 40 / 80 | 23.8 req/s, p95 2.30 s, load 7.06 | MEASURED |
| Staging k6, 80 / 160 | 6.6 req/s, p95 50.3 s, 13 % checks failed | MEASURED |
| Saturation point | ≈ 20–25 req/s of the read mix, CPU-bound | MEASURED (`SCALING.md` §2b) |
| Network RTT to generator | ≈ 160 ms, included in all latencies | MEASURED |

Not measured anywhere: chat send throughput on staging, uploads, render worker, calls/TURN, push, load from several IPs
(`SCALING.md` §2b). All UNKNOWN.

## 3. Derived figures

### 3.1 Requests per reader

Each k6 reader iteration = 3 requests (`/bootstrap`, `/feed`, `/app-config`) + 1 s think time (`SCALING.md` §2b).

```
req/s per reader = 3 / (1 s + iteration latency)
```

At 10 readers: 18.3 / 10 = **1.83 req/s per reader** → iteration latency ≈ 3 / 1.83 − 1 ≈ 0.64 s. ESTIMATED.

### 3.2 Throughput per vCPU on staging

```
req/s per vCPU = saturation req/s / vCPUs = (20…25) / 2 = 10…12.5
```

ESTIMATED. Only valid for this mix, with API, Postgres and Redis sharing the same 2 vCPU. It must not be scaled up to
larger hosts without a new run.

### 3.3 Supported active users on staging

```
safe readers = 10        (staging SLO: p95 < 500 ms, errors < 1 %; SCALING.md §2b)
```

MEASURED. As DAU: `DAU = peak req/s ÷ (req/s per DAU at peak)`. `SCALING.md` §3 gives 0.05–0.2 req/s per DAU at peak
as a planning figure, so 18 req/s ÷ 0.2…0.05 ≈ **90–360 DAU**. ESTIMATED, and the per-DAU rate itself is unmeasured.

### 3.4 DB connection budget

Pool settings (`backend/app/config.py`, `backend/app/db.py`): `POOL_SIZE` 10, `MAX_OVERFLOW` 20, `POOL_TIMEOUT` 30 s,
`POOL_RECYCLE` 1800 s, `STATEMENT_TIMEOUT_MS` 15000, pre-ping on. One pool per process (plus a second if
`DATABASE_READ_URL` is set).

```
max connections = hosts × workers × (POOL_SIZE + MAX_OVERFLOW)      (SCALING.md §3, config.py comment)
staging         = 1 × 2 × (10 + 20) = 60
```

Staging does not set `max_connections` for Postgres (`deploy/staging/docker-compose.yml`), so the image default applies.
The Postgres default is 100; it was not checked on the host, so the headroom (100 − 60 − admin/backup/migration
connections) is ESTIMATED. With the image default of 4 workers the formula gives 120, which would exceed 100: keep
`WEB_CONCURRENCY` at 2 on this host or lower the pool sizes. Note the background threads started in
`backend/app/main.py` (render, purge, schedule, risk, subs…) use the same per-process pool.

### 3.5 Request time limits

`REQUEST_TIMEOUT_SEC` 30 s (`config.py`; uploads, media and WebSockets exempt), gunicorn `timeout` 60 s,
`graceful_timeout` 25 s, `keepalive` 75 s, `max_requests` 20000 ± 2000 (`deploy/gunicorn.conf.py`). At the 80-reader
step p95 was 50.3 s (`SCALING.md` §2b), above the 30 s request limit; the link between those numbers and the 2 % errors
was not analysed: UNKNOWN.

## 4. Rate limits as capacity ceilings

From `backend/app/ratelimit.py`. Sliding window; Redis-backed when `REDIS_URL` is set (staging sets it), fail-open if
Redis is down.

| Bucket | Per user | Per IP | Window |
|---|---|---|---|
| Auth: `otp_request` / `otp_verify` / `login` / `register` / `mfa_verify` / `export` / `appeal` | 5 / 10 / 10 / 5 / 8 / 3 / 5 per identifier and per IP | same | 15 min |
| `message` | 60 | 600 | 60 s |
| `conv_create` | 20 | 200 | 600 s |
| `post`, `comment` | 30 | 300 | 600 s |
| `report` | 20 | 200 | 3600 s |
| `friend_request` | 30 | 300 | 3600 s |
| `upload_init` | 60 | 600 | 3600 s |
| `status`, `ping` | 30, 60 | 300, 600 | 3600 s |
| `orbit_share` | 20 | 200 | 3600 s |

Consequences for testing (derived from the table): one load-generator IP can sign in at most 5 OTP requests per
15 min, which is why the staging run saw OTP 429s and why `SCALING.md` §2b lists multi-IP load as not measured. One IP
can send at most 600 messages per minute (10/s), so a single-IP chat load test cannot exceed 10 msg/s.

## 5. WebSockets

| Item | Value | Label |
|---|---|---|
| WS connect p95 at 20 / 80 / 160 sockets | 446 ms / 2.72 s / 51.3 s | MEASURED (`SCALING.md` §2b) |
| Sockets held for 5–10 s each | test design | MEASURED |
| Idle sockets per staging host | not measured | UNKNOWN |
| 10–20k idle sockets per 4 vCPU pod | planning figure | ESTIMATED (`SCALING.md` §3) |
| Per-socket frame limit | 30 frames/s, 64 KB | config (`backend/app/realtime.py`) |

## 6. What to measure next

1. Re-run the §2b steps after any host change, with Postgres on a separate host, to get a true API-only req/s per vCPU.
2. Chat send, uploads, render and calls/TURN — all UNKNOWN today.
3. Load from several IPs to get past the per-IP auth limits.
4. Idle-socket capacity on one host.
5. Read `max_connections` on the staging Postgres and record the instance type.
