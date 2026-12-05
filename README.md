# VibeLoop

VibeLoop is a social and private-chat app built around one idea, **Mood**: a single feeling that colours your avatar,
feed, filters and status. It combines a feed (**Glow**), stories (**Blinks**), 24-hour status (**Moods**),
collaborative short video (**Loops** / **Flicks**), private messaging (**Hush**), 1:1 calls, communities
(**Squads** and **Hoods**), a 1,000-emoji library (**VibeMoji**) and creator money (plans, tips, store, payouts).

| Part | Folder | Stack | Runs at (dev) |
|---|---|---|---|
| API | [`backend/`](backend/) | FastAPI, PostgreSQL 16, optional Redis, WebSocket realtime | `:8787` |
| Admin console (Mission Control) | [`admin/`](admin/) | React + Vite | `:5173` |
| Mobile app | [`mobile/`](mobile/) | Expo / React Native (TypeScript) | Android APK (iOS not built yet) |
| Deploy | [`deploy/`](deploy/) | Docker, Compose, nginx, k8s manifests, staging scripts | — |

## Quick start

Full instructions: **[SETUP.md](SETUP.md)**. Short version:

```bash
# API (Python 3.12, as deploy and CI use; PostgreSQL 16 that you own: never a shared or production database)
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && set -a && . ./.env && set +a
export DATABASE_URL=postgresql+psycopg://<user>:<password>@127.0.0.1:<port>/vibeloop   # .env.example points at localhost:5432
.venv/bin/alembic upgrade head
SEED_PASSWORD='<choose one>' .venv/bin/python -m app.seed   # MADE-UP TEST DATA, never on production: demo people to sign in with
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8787
curl localhost:8787/health/ready                             # {"ok":true,"db":"up",...}

# Admin
cd admin && npm install && VITE_API_URL=http://localhost:8787 npm run dev       # :5173

# Ads Manager
cd web && npm ci && VITE_API_URL=http://localhost:8787 npm run dev              # :5180/ads/

# Landing site
cd landing && npm install && npm run build && npm run preview                  # :5289

# Mobile
cd mobile && npm install && npx expo start
EXPO_PUBLIC_API_URL=http://localhost:8787 npx expo export --platform web --output-dir dist   # web build
```
Checked step by step in a fresh clone on 5 Dec 2026 (vibeloop9; VIBELOOP-DOCUMENTATION/24-FINAL-REGISTERS/FINAL_HANDOVER.md section 6).

Demo logins (seeded, dev only): `riya@vibeloop.app` / `admin@vibeloop.app`, password: the `SEED_PASSWORD` you seed with (none is written here). Without it each account gets a random one; set it with `python -m app.set_password @handle`.
Never use the seed in a shared or production environment.

## Tests

```bash
cd backend && DATABASE_URL=postgresql+psycopg://<user>@127.0.0.1:<port>/vibeloop_test .venv/bin/python -m pytest -q
```

Each test **drops and recreates every table**, so the address is never guessed: `DATABASE_URL` must name this machine, a port other
than 5432, and a database whose name contains the word `test` or `e2e` (see `backend/tests/db_guard.py`). If several people or tools run tests on one machine at the same time, give each one
its own database, e.g. `DATABASE_URL=postgresql+psycopg://<user>@127.0.0.1:<port>/vibeloop_test_<name>`.

Load smoke tests: [`scripts/loadtest/`](scripts/loadtest/) (`smoke.py` needs no extra install; `k6-smoke.js` for k6).
Mobile screen crawler and E2E scripts: [`scripts/`](scripts/) (results in `crawl-report.json`).

## Branches, CI and deploy

- `develop` is the default branch. Open pull requests into `develop`; don't push to it directly.
- Every merge to `develop` runs the backend tests (about 14 minutes), deploys to **staging** and builds the staging APK
  ([`.github/workflows/deploy-staging.yml`](.github/workflows/deploy-staging.yml)).
- `main` is production; [`ci.yml`](.github/workflows/ci.yml) runs on it.
- Database changes are Alembic migrations in `backend/migrations/versions/`. Base a new migration on the current head of
  `develop` so there is only ever one head.

## Feature switches

Almost every feature is controlled from the admin console without an app release: server-driven app config
(`/app-config`, layered, ETag-cached), feature gates and kill switches. Money features are **off** until the admin
turns them on and configures Razorpay or Cashfree.

## Documentation

| Doc | What it covers |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, scaling plan |
| [docs/SCALING.md](docs/SCALING.md) | Load-test results and per-node planning numbers |
| [docs/SECURITY.md](docs/SECURITY.md) | Security model and hardening |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Operations: backups, restore, incidents |
| [docs/GAP_REGISTER.md](docs/GAP_REGISTER.md) | Feature status register (done / partial / missing / blocked); some rows are older than the code |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | Visual language and components |
| `docs/API_V2…V6_*.md` | API reference, one file per release |

## Recent additions

- **Payments:** refund records (full / partial, provider refund id) and reconciliation — ledger self-checks and
  comparison with a provider settlement export (`/admin/money/refunds`, `/admin/money/reconcile`).
- **Analytics:** DAU / WAU / MAU, stickiness, retention cohorts and an activation funnel (`/admin/analytics/*`).
  Only "this account was active on this day" is stored — no content, routes or IPs.
- **Blinks:** your own archive including expired Blinks (`/me/blinks/archive`) and profile highlights
  (`/me/highlights`, `/users/{id}/highlights`) that follow profile privacy; close-friends Blinks stay owner-only.
