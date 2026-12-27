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

**LoopVib addresses, beside the old ones.** In Hostinger, zone `dendoadd.in`, add type A records (name → value, TTL 300). Keep every old record.
Staging first: `api-staging.loopvib`, `admin-staging.loopvib`, `www-staging.loopvib` → the address `api-staging.vibeloop.dendoadd.in` has today.
Then production: `api.loopvib`, `admin.loopvib`, `loopvib` → the Elastic IP (the address `api.vibeloop.dendoadd.in` has today).
Order on each host, with the owner's approval for each deploy:
1. Every new name answers (`dig +short <name>`). Then set `API_HOST_NEW`, `ADMIN_HOST_NEW`, `WEB_HOST_NEW` in `.env` and deploy. Caddy gets the certificates.
2. Open the new pages and sign in (sign-in is kept per address, so everyone signs in once more there). Add the new admin address to Google's allowed sign-in origins.
3. Set `LINK_WEB_HOST` and `LINK_ADMIN_HOST` to the new names, so emails and shared links use them, and rebuild `web`.
   The website's "Use LoopVib in your browser" link goes to `https://LINK_APP_HOST/app` (default: the website's own host; Caddy serves the web app there too since 28 Dec, behind the same admin switch, whose address in Admin → Websites → web app must then be that host). It never shows the admin address; set `LINK_APP_HOST` only to move it.
4. Set `OLD_PAGES_REDIRECT=on`. Page views move (302); the API, `/api/` and `/.well-known/` stay on the old address for installed apps and payment callbacks.
Undo at any step by emptying the setting. Passkeys belong to the old domain (`PASSKEY_RP_ID`): people who use one add a new one after that setting changes.

**Website switches.** The public website, the Ads Manager website and the web app answer 404 until an admin turns each one ON with its address
(Admin > Websites). Do this right after the first deploy, before the smoke test. The Play Store needs the privacy page, so keep the public website ON once the app is listed.

## 3. Host .env (never committed)
On the host, write `deploy/production/.env` from the Secrets Manager secret `vibeloop/prod/app` (the instance role can read it):
API_HOST, ADMIN_HOST, WEB_HOST, DB_HOST (RDS endpoint), DB_USER=vibeloop, DB_NAME=vibeloop, DB_PASSWORD, JWT_SECRET, APPROVAL_SECRET,
OTP_SECRET, MASTER_KEY, AI_HASH_KEY, PII_INDEX_KEY, MEDIA_LINK_KEY, HMAC_ROOT_KEY (these four: 32+ characters, all different; never replace an
AI_HASH_KEY or PII_INDEX_KEY the server already uses), HMAC_LEGACY_UNTIL (first deploy only), CONTACT_HMAC_KEYS (32+ characters; "Find people by number" needs it), TURN_SECRET, TURN_PUBLIC_IP (Elastic IP), METRICS_TOKEN, S3_BUCKET, BACKUP_BUCKET.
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

### Coming back from a backup
What there is: RDS keeps 7 days and can go back to any minute in them. The nightly dump (`s3://$BACKUP_BUCKET/db/`, encrypted by S3) is kept 35 days, deleted versions 7 more.
Take RDS whenever it still works. The dump loses up to a day, also blocks and privacy settings made in it.
Not in either: photos and videos (S3 media bucket, one copy, no old versions), ID documents (the `trust-data` volume, on purpose), and the keys of `.env` (Secrets Manager `vibeloop/prod/app`, and the owner's private keys folder).
Without the same MASTER_KEY the stored provider keys can't be read; without the same PII_INDEX_KEY people aren't found by email or phone.

1. Stop the API and the worker: `docker compose ... stop api worker`.
2. RDS: restore to a point in time as a NEW instance, and put its address in `.env` as DB_HOST.
   Dump: copy it and its `.sha256` from S3, then `KEEP=1 ADMIN_URL='postgresql://USER:PASSWORD@DB_HOST:5432/postgres?sslmode=require' scripts/ops/restore-test.sh FILE.dump`.
   The host needs the PostgreSQL 16 tools; without them run it inside the `postgres:16` image.
   It makes a new database, checks it and prints its name: put that in `.env` as DB_NAME. The old database stays as it is.
3. Upgrade it to this version: `docker compose ... run --rm api alembic upgrade head` (step 4 needs every table).
4. `docker compose ... run --rm api python -m app.after_restore --check`, read it, then the same with `--accounts N` instead, N being its `accountsInAll`. It erases again who was erased since, hides who asked for it, and stops
   planned messages, pushes and campaigns that went out already. Sending real payouts is off afterwards: compare with the provider first, then the owner allows it again.
   Add `--sign-out` if a stolen phone or account may have been signed out since the backup. Everybody then signs in again, which costs one code by SMS for each phone sign-in.
   With another number it changes nothing. The same step goes before the first start of any copy of the database that uses the same media bucket.
   The list is renewed every minute. An account erased in the last minute before the restored time may come back without notice: after an RDS restore, look at the erasures of that minute in the old database, if it still opens.
   A backup from before this version knows no list: add `--list` with the name of the newest `leavers-….json` in the media bucket (under `S3_PREFIX`).
   Don't restore the media files to the same old time: the list lies with them, and an equally old list shows nothing. Keep the newest `leavers-….json`.
5. Start: `docker compose ... up -d api worker`. Until step 4 is done the background jobs wait by themselves.

Every host does steps 1 and 5; steps 2 to 4 are done once, on one host. All hosts need the same `.env`.

## Depends on
- `ERASURE_HOLD` stays 1 until the unsettled-money check (39) is live.
- Worker split (`WORKER_MODE=off` + `python -m app.worker`) — #203.
- Production signing: Android release keystore + Play Console; iOS one-app TestFlight (#211).

## Upgrade to Option B later
ALB + 2 hosts (same compose, api/worker), RDS Multi-AZ (modify instance), ElastiCache Valkey for REDIS_URL. No code change.
