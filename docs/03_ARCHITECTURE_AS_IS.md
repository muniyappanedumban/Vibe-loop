# 03 · Architecture as is

Status as of 26 Dec 2026, `main` @ fe52d1ecf. Written from the code and the deploy files. The path to larger numbers is in
[ARCHITECTURE.md](ARCHITECTURE.md) and [SCALING.md](SCALING.md); this file does not repeat it. Whether a feature is switched on for
people is decided in the admin console and is not stated here.

## 1. Parts

| Part | Code | Runs as (production compose file) |
|---|---|---|
| Mobile app: Glow (social) and Hush (chat) | `mobile/` (Expo 58, React Native 0.88, React 19) | Android and iPhone app; the same code as a web app under `/app/` |
| Phone modules of our own | `mobile/modules/` (heat, casting, sound, TV, wallpaper, widget, photo, video) | Inside the app; a change needs a new app build |
| Admin console | `admin/` (React 19, Vite 8) | Static files served by `caddy` |
| API | `backend/app` (FastAPI, SQLAlchemy 2, Alembic; about 1,200 modules) | `api`, gunicorn with two processes |
| Background worker | `backend/app/worker.py`, `jobs.py` | `worker`: the one runner of timed jobs |
| Public website, Ads Manager site | `landing/` (prerendered pages, contact service) | `web`; Ads Manager under `/ads/` |
| Database | PostgreSQL 16 | Managed service (RDS), outside the compose file |
| Cache, limits, presence, live events | Valkey 8 (Redis protocol) | `redis` |
| Media | `storage.py` | S3 bucket; local disk while a file is being worked on |
| Call relay | coturn | `turn` |
| Large calls and live video | LiveKit, `livekit.yaml` | `livekit`, started only with the `live` profile |
| Backup | `backup-s3.sh` | `backup`: every night, with a checksum, to S3 |

### Product areas in the backend

All of them are modules of the one API and share its accounts, switches, money book and audit log.

| Area | Main modules |
|---|---|
| Accounts, sign-in, safety | `routes_identity`, `security`, `routes_trust`, `risk_cases`, `report_desk`, `audit_chain`, `compliance` |
| Glow: posts, videos, feed | `routes_feed`, `post_*`, `ranking`, `feed_scale`, `render`, `routes_live` |
| Hush: chats, groups, calls | `routes_chat`, `chat_*`, `realtime`, `calls`, `group_calls`, `e2ee_devices` |
| Shop, orders, food | `shop_*` (catalogue, orders, payment, languages, reports) |
| Lift (shared rides) and travel | `lift_*`, `travel_*`, `trip_*` |
| Sites (own web pages, cards) | `sites`, `sites_manager`, `site_*` |
| Ads and promotions | `ads_*`, `campaigns`, `shop_ads`, `house_ads` |
| Money | `ledger`, `money_*`, `pay_orders`, `routes_subs`, `routes_recon`, `providers/` |
| Business tools | `biz_api`, `biz_webhooks`, `lead_*`, `support_*`, `business_*`, `brand_*` |
| RAJI, the assistant | `rji_*`; free models on our own server or on the phone, never a paid one |
| Engines of December | `engines26`, `engine_packs`, `handy*`; most of their work runs on the phone (`mobile/src/engines`) |

## 2. How a request travels

1. TLS ends at Caddy. The API host goes to `api:8000`. The admin host serves the console, `/app/` and `/ads/`. The
   website host goes to `web:8080`. The public sites open only when an admin has switched them on (Admin, Websites).
2. The API's middleware, outermost first: version (`/v1/x` is `/x`, `api_version.py`), database hand-back, request id and log, admission and
   address limits, time limit, compression, CORS, security, feature gates, section ages, sign-up, business team roles.
3. Then the router of the area. Sign-in is a bearer token plus a check that this sign-in still counts. Rights and switches are checked on
   the server; hiding something in the app is never the only check.
4. `observability.py` measures each route, collects app errors and raises alerts.
5. Outside services (payments, SMS, mail, push) are called through `providers/`, `push.py` and the outbound guards. Their keys are stored
   encrypted; every feature has a way to work without an optional key.

## 3. Config layering (`backend/app/config_resolver.py`)

- Layers are deep-merged **base → country → zone → slab → lang** (`resolve_with`). Layer keys match
  `LAYER_RE`: `base`, `country:XX`, `zone:…`, `slab:…`, `lang:xx`.
- Storage: layers in KV namespace `config`; version in KV `("config_meta","version")`; zones, slabs and languages in
  KV namespace `appcfg` (defaults `DEFAULT_ZONES`, `DEFAULT_SLABS`).
- `feature_registry.py` lists every switch with its type, what it needs, holds and step-by-step roll-outs; it only narrows what the layers
  allow. `feature_center.py` adds rules for one person, an age, a state or city, a plan or a phone. New features arrive switched off.
- Zone comes from the country (`zone_for`); slab from follower count (`slab_for`). Output depends only on
  (version, country, zone, slab, lang), so many users share one cache entry; writes bump the version.
- `BASE` holds modules, navigation, screens, features, limits, fees, languages and call settings (relay sign-in via `GET /rtc/ice`).
  User App Settings come from `user_app.py`.
- Served to apps as `/app-config` with ETag (ARCHITECTURE.md). Feature flags are enforced server-side by
  `FeatureGateMiddleware`, not only hidden in the UI.

## 4. How the parts talk

| From, to | Way |
|---|---|
| Apps to API | HTTPS with JSON; lists by cursor; writes that may be repeated carry an id of the client |
| API to apps, live | WebSocket `/ws` (`realtime.py`): messages, receipts, typing, call signals, notices |
| Between API processes | Redis channel `vl:rt`; each process delivers to its own sockets and asks the database whether a sign-in still counts |
| To a sleeping phone | Push (`push.py`), sent outside the request; failed ones are tried again (`deadletter.py`) |
| Phone to phone, calls | WebRTC, directly or over the relay; small groups each with each, larger ones over LiveKit |
| Phone to phone, nearby chat | WebRTC data line in one Wi-Fi, joined by two codes, no server (`mobile/src/engines/near*`) |
| API to worker | The database (job rows, claimed one by one) and Redis (heartbeats); there is no separate queue service |
| Payments to us | Signed messages of the provider, each counted once; the app never marks anything paid |
| Us to a business | Signed webhooks (`biz_webhooks.py`) and the business API with its own keys (`biz_api.py`) |

Private chats are locked on the phone (`mobile/src/chat`); the server stores and passes on what it cannot read. Presence is shared through Redis.

## 5. Jobs

`start_loops` in `backend/app/main.py` starts close to 50 loops through `jobs.py`. On the live server the API runs with
`WORKER_MODE=off`, so they run in `worker` only.

- **One at a time:** most loops take a PostgreSQL advisory lock of their name. If a second worker runs, it waits and takes over when the first stops.
- **Shared work:** video renders and campaigns lock their rows and claim them one by one, so several processes may work side by side.
- **Heartbeat:** each loop reports when it ran and when it runs next; a late one shows in Admin and raises an alert.
- **After a restore:** loops wait until `after_restore.py` has applied what must not come back, such as erased accounts.

| Group | Examples |
|---|---|
| Every few seconds to minutes | scheduled posts, planned chat messages, Safe Arrival, video renders, call plans, RAJI reminders |
| Hourly or a few times a day | fraud scan, shop orders and holds, ad links, bills, support ticket age, posts that end |
| Nightly or daily | money reconciliation, retention, erasing accounts, statistics, ad reports |
| Always there | media copy to S3, database watch, ad counts of each process |

## 6. Storage

| Data | Where |
|---|---|
| People, posts, chats, orders, money | PostgreSQL, changed only by Alembic migrations (over 150); times in milliseconds |
| Settings, switches, small job state | `KV` table in the same database, with a version, an owner of each change and undo |
| Photos, videos, files | S3; the local copy goes once the size in the bucket is confirmed. Private media only by short signed links |
| Limits, presence, heartbeats | Redis; can be lost without losing data |
| Keys, identity papers | PostgreSQL, encrypted by the app |
| On the phone | sign-in and chat keys in secure storage; drafts, small settings, and most of what the engines keep |

## 7. Live server

```
 apps, browsers ──443──▶ caddy ──▶ api (2 processes) ──▶ PostgreSQL 16 (managed)
                          │          │        └──▶ redis ◀── worker (timed jobs) ──▶ PostgreSQL, S3
                          │          └──▶ S3 (media)
                          ├──▶ web (public website)
                          └── admin console, /app/ (web app), /ads/ (Ads Manager)
 calls ──▶ turn (relay)      livekit (only with the "live" profile)      backup ──nightly──▶ S3
```

- One host with Docker Compose (`deploy/production/docker-compose.yml`) in the Mumbai region; database and media are managed services.
- Logs go to CloudWatch; `live-watch.yml` looks at the live addresses every hour.
- Staging has the same shape with its own database (`deploy/staging/`). `deploy/docker-compose.prod.yml` and `deploy/k8s/` are the prepared
  way to several API copies with PgBouncer and a read copy; they are not what runs today.

## 8. How a release goes out

1. Each session works on its own commit. One session joins them into the one working branch, `Krishna35250`, after the tests of what changed.
2. `Krishna35250` is merged into `main`. CI (`ci.yml`) tests `main`; quality, security, CodeQL and licence checks run on the working branch.
3. `deploy-production.yml` is started by hand and takes the exact commit CI tested: keep the old images, build, back up the database, upgrade it
   while the old version still runs, replace the containers, check health. If a step fails, the old version stays.
4. The web app and the Ads Manager follow with `publish-web.sh`.
5. Going back changes the code only, never the database (`deploy/production/README.md`, "Going back"). Migrations are therefore written to add, not to take away.
6. The Android app is built by `build-production-apk.yml` or on a computer and signed by the owner. Phone modules need a new app; most other changes
   are steered by the server's settings.

## Read next

[SCALING.md](SCALING.md) · [operations/BACKUP_AND_RECOVERY.md](operations/BACKUP_AND_RECOVERY.md) · [operations/MEDIA_STORAGE.md](operations/MEDIA_STORAGE.md) ·
[12_MIGRATION_PLAN.md](12_MIGRATION_PLAN.md) · [27 runbooks](27_RUNBOOKS_INCIDENT_RESPONSE.md)
