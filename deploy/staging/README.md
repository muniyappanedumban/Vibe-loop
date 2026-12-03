# Staging runbook: when GitHub Actions can't run

GitHub Actions normally tests every PR, deploys `develop` to staging and builds the signed staging APK
(see `.github/workflows/`). If Actions is unavailable (for example, the account's Actions billing or spending
limit blocks jobs with "recent account payments have failed or your spending limit needs to be increased"),
use the same steps by hand.

## 1. Checks before merging (same as `ci.yml`)
| Job | Commands |
|---|---|
| Backend | `alembic upgrade head` on an empty Postgres 16, then `python -m pytest -q -n 4 --timeout=120` in `backend/` (in CI's own throwaway database, never on the staging server: the tests drop every table) |
| Admin | `npm ci && npm run build` in `admin/` |
| Mobile | `npm ci && npx tsc --noEmit` in `mobile/` |

Run them on the PR merged into the latest `develop`, not on the PR branch alone. Record the pass counts in the merge
commit body.

## 2. Deploy staging (same as the `deploy` job)
```bash
ssh -i ~/.ssh/<staging key> ubuntu@<staging host> 'set -e
  cd ~/vibeloop
  git fetch origin develop
  git reset --hard origin/develop
  docker compose -f deploy/staging/docker-compose.yml --env-file deploy/staging/.env up -d --build
  docker image prune -f'
for i in $(seq 1 30); do curl -fsS https://api-staging.vibeloop.dendoadd.in/health/ready && break; sleep 10; done
```
Database migrations run when the api container starts (`alembic upgrade head`). The `backup` service takes a daily
dump. Before a deploy that adds migrations, take one by hand (on the server, in `~/vibeloop`):
```bash
docker compose -f deploy/staging/docker-compose.yml --env-file deploy/staging/.env exec -T backup sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h db -U vibeloop -d vibeloop -Fc -f /backups/vibeloop-predeploy-$(date -u +%Y%m%d-%H%M%S).dump'
```

**Rollback:** `docker tag vibeloop-staging-api:previous vibeloop-staging-api:latest` on the server, then
`SKIP_MIGRATE=1 docker compose ... up -d --no-build api`. The database stays as it is: the old code doesn't know the newer revisions, so without
`SKIP_MIGRATE=1` it would not start. Don't downgrade a database people use; some downgrades delete data.

## 3. Staging APK (same as the `Staging APK` job)
```bash
deploy/staging/build-apk-local.sh              # signed with ~/vibeloop-staging.jks; asks for the password in your terminal
deploy/staging/build-apk-local.sh --test-key   # Android debug key; for emulator/device testing only
```
The APK and its SHA-256 are written to `dist-apk/` (git-ignored). The version code defaults to the latest
"Deploy staging" run number + 1, so the next CI build still installs over it.

A `--test-key` build has a different signature from CI builds. Uninstall `app.vibeloop.mobile.staging` before
switching between the two.
