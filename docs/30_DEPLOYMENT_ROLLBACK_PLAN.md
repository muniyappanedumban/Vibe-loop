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
