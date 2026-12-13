# 30 · Deployment and rollback plan

## Staging (today)
- **What deploys:** `develop` after each passing merge train, over SSH (same steps as `.github/workflows/deploy-staging.yml`).
  Details are in `deploy/staging/README.md`.
- **Order:** take a pre-migration dump if the diff has migrations → `git reset --hard <tested sha>` (the script refuses if
  develop moved past the tested sha) → `docker compose up -d --build` (the api runs `alembic upgrade head` on start) →
  poll `/health/ready` for 5 minutes.
- **Web app:** `deploy/staging/publish-web-app.sh` uploads the Expo web build to `admin-staging/app/`.
- **APK:** CI, or `deploy/staging/build-apk-local.sh` (owner types the keystore password).
- **Rollback:** `git reset --hard <previous good sha>` and the same compose command. Undo a migration with
  `alembic downgrade <rev>` in the api container, or restore the `vibeloop-predeploy-*` dump (`RUNBOOK §4`).
- **Triggers to roll back:** `/health/ready` not green within 5 minutes, any high alert in Admin → Vitals, a 5xx rate above 2% over
  5 minutes, or a failed smoke check on a core journey (sign-in, feed, chat send).

## Production (plan; owner sets up the environment)
- Separate AWS account/VPC or at least separate hosts, DB and secrets. Never share staging credentials.
- Same container images, promoted by digest from a tagged release commit (`release/<date>`), not rebuilt.
- Blue/green or rolling with readiness checks. Migrations must be backward-compatible for one release (expand → migrate →
  contract) so a rollback doesn't need a downgrade.
- Manual approval step before `alembic upgrade head`. The pre-deploy snapshot is kept for 14 days.
- App releases: staged rollout in Play Console (5% → 20% → 100%) with a crash-rate gate (Admin → Vitals client crashes).

## Release checklist (every deploy with a migration)
Script: `backend/scripts/migration_safety.py`. CI runs heads + roundtrip + backup in `deploy-check.yml` (Migration round trip).
1. `python scripts/migration_safety.py heads`: one head, or stop.
2. Round trip on a copy, never the live DB: restore last night's dump into a scratch DB, then
   `MIGRATION_SCRATCH_OK=1 DATABASE_URL=<scratch> python scripts/migration_safety.py roundtrip`.
3. Backup right before: `DATABASE_URL=<live> python scripts/migration_safety.py backup vibeloop-predeploy-<date>.dump` (keep 14 days).
4. Deploy (owner approval for production). The api runs `alembic upgrade head` on start.
5. Smoke: `python scripts/migration_safety.py smoke https://<host>`: `/health/ready` 200 within 5 minutes, then sign-in, feed and chat send.
6. Rollback if step 5 fails or a trigger above fires: previous good sha + the same compose command; then `alembic downgrade <previous head>`,
   or `pg_restore --clean --no-owner -d <live> vibeloop-predeploy-<date>.dump` if the downgrade loses data.
