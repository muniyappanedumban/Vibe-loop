# Production — Option A (owner-approved 27 Nov 2026)

One EC2 host (t3.large, Docker Compose like staging) + Amazon RDS PostgreSQL 16 (db.t4g.medium, single-AZ, 7-day automated
backups, encrypted, not public) + S3 for media (no CloudFront) + Secrets Manager + CloudWatch alarms to support@dendo.store.
Region ap-south-1, everything tagged `Project=vibeloop`; the owner's other projects' resources (untagged) are never touched. Rough cost: US$110–160/month
before media traffic.

## 1. Provision (once)
`python deploy/production/provision_aws.py` with credentials for account 012457436392 (or paste it into the AWS MCP
run_script). Idempotent. It prints the Elastic IP, the RDS endpoint and the CloudFront media URL.
Confirm the SNS e-mail subscription mail sent to support@dendo.store.

## 2. DNS (owner, Hostinger)
A records → the Elastic IP: `api.vibeloop.dendoadd.in`, `admin.vibeloop.dendoadd.in`, `vibeloop.dendoadd.in`.

## 3. Host .env (never committed)
On the host, write `deploy/production/.env` from the Secrets Manager secret `vibeloop/prod/app` (the instance role can read it):
API_HOST, ADMIN_HOST, WEB_HOST, DB_HOST (RDS endpoint), DB_USER=vibeloop, DB_NAME=vibeloop, DB_PASSWORD, JWT_SECRET, APPROVAL_SECRET,
OTP_SECRET, MASTER_KEY, AI_HASH_KEY, PII_INDEX_KEY, MEDIA_LINK_KEY, HMAC_ROOT_KEY (these four: 32+ characters, all different; never replace an
AI_HASH_KEY or PII_INDEX_KEY the server already uses), HMAC_LEGACY_UNTIL (first deploy only), TURN_SECRET, TURN_PUBLIC_IP (Elastic IP), METRICS_TOKEN, S3_BUCKET, BACKUP_BUCKET.
Keep a copy in the owner's private keys folder (~/Desktop/VibeLoop-Keys), as agreed.

## 4. Deploy
**Switching to S3, or any deploy over the version of 27 Nov 2026: follow docs/operations/PROD_S3_RELEASE_388.md (with rollback).**
`docker compose -f deploy/production/docker-compose.yml --env-file deploy/production/.env up -d --build`
(migrations run on API start). The workflow does it in safer steps: keep the old images as `:previous`, build, back up the database,
upgrade it while the old version still runs, and only then replace the containers. If a step fails, the old version stays. Then the user app on the web and the Ads Manager:
`publish-web.sh` (build on a computer, install on the host, back; without `--yes` it only says what it would do).

### Going back
Only the code goes back; the database stays (a downgrade can delete data). The old code doesn't know the newer revisions, so it must not run the
upgrade: `SKIP_MIGRATE=1`. From the host's checkout, as it is:
```
for s in api worker; do docker tag vibeloop-prod-$s:previous vibeloop-prod-$s:latest; done
SKIP_MIGRATE=1 docker compose -f deploy/production/docker-compose.yml --env-file deploy/production/.env up -d --no-build api worker
```
`:previous` is the version before the last deploy; `docker images` shows the older ones as `kept-<date>`.
Use this at once too if a deploy stopped after the database upgrade and the old API doesn't come back (possible on the first deploy with these steps).
Don't go back to code without the email index (before migration b7c9e1f3a5d2) while `features.piiEncrypted` is ON.

**Forward again:** after the next normal deploy run `docker compose ... exec -T api python -m app.refill`. The old code didn't keep the newest message of
each chat, the hashtag rows, and the email and phone indexes; a changed email would keep its old index.
It also fills the email and phone indexes of people who never had them: the same as the owner's backfill in the admin panel.

The version of 27 Nov 2026 has its own way back: `rollback/`. If an upgrade stops halfway, start it again: it goes on where it stopped.

## Depends on
- `ERASURE_HOLD` stays 1 until the unsettled-money check (39) is live.
- Worker split (`WORKER_MODE=off` + `python -m app.worker`) — #203.
- Production signing: Android release keystore + Play Console; iOS one-app TestFlight (#211).

## Upgrade to Option B later
ALB + 2 hosts (same compose, api/worker), RDS Multi-AZ (modify instance), ElastiCache Valkey for REDIS_URL. No code change.
