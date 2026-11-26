# 03 · Architecture as is

Status as of 26 Nov 2026, develop @ c8b5174. What runs today on staging, written from the code. The target design and
scaling path are in [ARCHITECTURE.md](ARCHITECTURE.md) and [SCALING.md](SCALING.md); this file does not repeat them.
Note: ARCHITECTURE.md "Main data flows" still says clients poll for chat; the realtime section at its end (and
`realtime.py`) supersede that.

## 1. Components

| Component | Code | Runs as (staging) |
|---|---|---|
| Mobile app (Glow + Hush) | `mobile/` (Expo / React Native) | Staging APK; web build served at `https://ADMIN_HOST/app/` (Caddyfile `handle_path /app/*`) |
| Admin console (Mission Control) | `admin/src` (React / Vite) | Static files in the `caddy` image (`deploy/staging/Dockerfile.admin`) |
| API | `backend/app` (FastAPI, SQLAlchemy 2, Alembic) | `api` service: `alembic upgrade head` then gunicorn, `WEB_CONCURRENCY: "2"` |
| Server-rendered public pages | `backend/app/public_site.py` (PR #72) | Inside the API |
| Public website | `landing/` (prerendered pages + contact API on :8080) | `web` service |
| Database | Postgres 16 | `db` service, volume `pg` |
| Cache / rate limits / realtime fan-out | Redis 7.4 | `redis` service (`REDIS_URL` set) |
| TURN relay | coturn 4.6 | `turn` service, `network_mode: host` |
| Backups | `deploy/staging/backup.sh` | `backup` service, nightly `pg_dump`, 7 days kept |
| External providers | `backend/app/providers/` (razorpay, razorpayx, cashfree, cashfree_payouts, msg91); push via Expo (`push.py`) | Keys in Admin → Plugs, encrypted with `MASTER_KEY` (`crypto_store.py`) |

## 2. Request flow

1. TLS ends at Caddy (`deploy/staging/Caddyfile`): `API_HOST` → `api:8000`; `ADMIN_HOST` → admin static (+ `/app/`
   user web app); `WEB_HOST` → `web:8080`. HSTS on API and admin hosts.
2. Middleware in `main.py`, outermost first (Starlette runs the last added first): `RequestContextMiddleware`
   (request id, JSON log, presence) → `TimeoutMiddleware` (`REQUEST_TIMEOUT_SEC`) → `JsonGZipMiddleware` → CORS →
   `SecurityMiddleware` → `FeatureGateMiddleware` (admin kill switches, `flags_enforce.py`).
3. `observability.install(app)` adds metrics, an error ring, `/client-errors` and alerts; Sentry only if `SENTRY_DSN`.
4. Routers: identity, media, add-on batches `addons/routes_addons_b2..b17`, security, trust, chat, config, then the
   `routes_*` modules. Auth is a bearer JWT plus one user read per request (ARCHITECTURE.md).
5. Responses go out with `X-Request-ID`, `ETag` and `Retry-After` exposed (CORS `expose_headers`).

## 3. Config layering (`backend/app/config_resolver.py`)

- Layers are deep-merged **base → country → zone → slab → lang** (`resolve_with`). Layer keys match
  `LAYER_RE`: `base`, `country:XX`, `zone:…`, `slab:…`, `lang:xx`.
- Storage: layers in KV namespace `config`; version in KV `("config_meta","version")`; zones, slabs and languages in
  KV namespace `appcfg` (defaults `DEFAULT_ZONES`, `DEFAULT_SLABS`).
- Zone comes from the country (`zone_for`); slab from follower count (`slab_for`). Output depends only on
  (version, country, zone, slab, lang), so many users share one cache entry; writes bump the version.
- `BASE` holds modules, nav, screens (`DEMO_ONLY_SCREENS` = Editor, Copilot, Live are off), features (money flags off,
  `orbit` off), limits, fees, languages, `rtc` (public STUN only; TURN credentials via `GET /rtc/ice`). User App
  Settings come from `user_app.py`.
- Served to apps as `/app-config` with ETag (ARCHITECTURE.md). Feature flags are enforced server-side by
  `FeatureGateMiddleware`, not only hidden in the UI.

## 4. Realtime (`backend/app/realtime.py`)

- WebSocket `/ws`, authenticated with the JWT (`_auth`). An in-process `Hub` keeps connections.
- `publish(uids, evt)` is safe from sync handlers and async code. With `REDIS_URL`, events go on Redis channel `vl:rt`
  and every process delivers to its own sockets (one subscriber thread per process).
- Presence is shared through Redis hash keys `vl:on:<uid>` (node id → heartbeat); without Redis it is local only.
- Notices are tracked on the DB session and flushed after commit (`_track`, `_flush_notices`).
- Admin Realtime Monitor (`perm("ops")`) shows counts for **this process only** (`hub.stats`).
- Push sends run in a background thread pool (`push.py`, Expo or FCM token), drained for up to 10 s on shutdown.
- Calls: 1:1 WebRTC with coturn (`calls.py`); group calls are mesh for ≤ 4 (`group_calls.py`, `limits.groupCallMax`).
  No SFU service is in the staging compose file.

## 5. Background work (lifespan in `backend/app/main.py`)

There is no job queue. At startup each API worker process does the following (with `WEB_CONCURRENCY: "2"`, two copies run):

| Loop / task | Function | What it does (from the code comments) |
|---|---|---|
| Upload cleanup (once) | `routes_uploads.cleanup_abandoned` | Removes resumable uploads older than 24 h |
| purge | `routes_trust.purge_loop` | Erases accounts past their deletion date (hourly) |
| addons | `routes_addons.addons_loop` | Safe Arrival overdue alerts (every minute) |
| render | `render.render_loop` | FFmpeg video renders, jobs in KV `ns=render` |
| schedule | `routes_schedule.schedule_loop` | Scheduled posts go live (every 30 s) |
| risk | `routes_risk.risk_loop` | Fraud and risk scan (KV `risk/settings` `scanEveryMin`) |
| subs | `routes_subs.subs_loop` | Renewals, grace, expiry (KV `money/subs` `advanceEverySec`) |
| recon | `routes_recon.recon_loop` | Nightly reconciliation + refund sync (KV `money/recon`) |

All are daemon threads stopped by one `Event` at shutdown. Guarding across gunicorn workers: `subs`, `risk` and `recon`
take a Postgres `pg_try_advisory_xact_lock` (`routes_subs.py`, `routes_risk.py`, `routes_recon.py`); `render` claims jobs
with `FOR UPDATE SKIP LOCKED` (`render.py`). Guarding for `purge`, `addons` and `schedule` is UNKNOWN (not checked).

## 6. Storage

| Data | Where | Notes |
|---|---|---|
| Relational data | Postgres 16, Alembic migrations ([12_MIGRATION_PLAN.md](12_MIGRATION_PLAN.md)) | Epoch-ms `BIGINT` timestamps (ARCHITECTURE.md) |
| Small config / job state | `KV` table (namespaces `config`, `appcfg`, `render`, `money/*`, `risk`) | Same database |
| Media | `MEDIA_DIR=/var/lib/vibeloop/media`, Docker volume `media` | Local disk; no S3 code in `backend/app`. Chat media served by signed links |
| Rate limits, presence, fan-out | Redis (no persistence configured in compose) | |
| Backups | volume `db-backups`, mounted read-only in `api` for Admin → Vitals | Same host as the DB (R-04) |
| Provider secrets, TOTP, KYC | Postgres, Fernet with `MASTER_KEY` | `crypto_store.py` |

## 7. Deploy topology (staging)

```
 Internet ──443/80──▶ caddy ──▶ api:8000 (gunicorn ×2 workers) ──▶ db (Postgres 16)
                        │                │                        └▶ redis
                        │                └─ volumes: media, db-backups (ro)
                        ├──▶ web:8080 (landing/)
                        └── admin static + /app/ user web build
 turn (coturn, host network, 3478 + 49160–49200/udp)      backup (pg_dump nightly → db-backups)
```

- One EC2 host (2 vCPU / 1.9 GB) runs everything via Docker Compose (`deploy/staging/docker-compose.yml`);
  measured ceiling ≈ 20–25 req/s ([SCALING.md §2b](SCALING.md)).
- Staging runs `ENV: dev` with `DEMO_OTP: "1"`; secrets are required by `${…:?}` guards.
- Deploys: GitHub workflow `.github/workflows/deploy-staging.yml`, with a local fallback while Actions is blocked
  ([28](28_TEST_STRATEGY_AND_RESULTS.md), `deploy/staging/README.md`).
- Production artefacts exist but are not deployed: `deploy/docker-compose.prod.yml`, `deploy/nginx/`, `deploy/k8s/`,
  `deploy/pgbouncer.ini.example` (SCALING.md §6).

## UNKNOWN

- Whether `purge_loop`, `addons_loop` and `schedule_loop` are safe to run in both gunicorn workers.
- Redis persistence / eviction settings beyond the compose defaults.
