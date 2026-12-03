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
OTP_SECRET, MASTER_KEY, TURN_SECRET, TURN_PUBLIC_IP (Elastic IP), METRICS_TOKEN, S3_BUCKET, BACKUP_BUCKET.
Keep a copy in the owner's private keys folder (~/Desktop/VibeLoop-Keys), as agreed.

## 4. Deploy
**Switching to S3, or any deploy over the version of 27 Nov 2026: follow docs/operations/PROD_S3_RELEASE_388.md (with rollback).**
`docker compose -f deploy/production/docker-compose.yml --env-file deploy/production/.env up -d --build`
(migrations run on API start). Publish the web app to `deploy/production/web-app`.

## Depends on
- `ERASURE_HOLD` stays 1 until the unsettled-money check (39) is live.
- Worker split (`WORKER_MODE=off` + `python -m app.worker`) — #203.
- Production signing: Android release keystore + Play Console; iOS one-app TestFlight (#211).

## Upgrade to Option B later
ALB + 2 hosts (same compose, api/worker), RDS Multi-AZ (modify instance), ElastiCache Valkey for REDIS_URL. No code change.
