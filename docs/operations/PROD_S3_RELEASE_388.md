# Production on S3 without CloudFront: release and rollback (#388)

Prepared on 30 Nov 2026. **Nothing here has been run.** Every step needs the owner's "deploy", for one exact commit. No GitHub run before the
seed-password fix.

## 1. Facts read on 30 Nov (read only; read them again on the day)
| What | Found |
|---|---|
| Live version | 88abe86, image a5c567a225a0 of 27 Nov. No storage.py, no worker.py, no boto3: changing settings alone can't turn S3 on |
| Host | t3.small (1.9 GB, about 950 MB available), 20 GB disk free, metadata hop limit 2 |
| Media | volume `vibeloop-prod_media`: 0 files; `media_files`: 0 rows; bucket `vibeloop-prod-media-…`: 0 objects |
| Bucket | public access blocked, AES256, no versioning, no bucket policy, no CORS. Role: get, put, delete, list |
| Database | revision d5a7c9e1f3b4, 1 user; 0 orders, payouts, refunds, subscriptions, ledger entries |
| Erasure | hourly loop ON in the API; 0 accounts waiting, 0 due, 0 erased, 0 requests |
| Backups | RDS: 7 days, deletion protection on. Backup bucket: versioning on, objects present. **No restore has been tested** |
| Host override | forces MEDIA_BACKEND=local and keeps the worker off. Left in place, S3 stays off **and no background job runs at all** |

## 2. Erasing accounts
The live version, develop, S3 wave 302eed5f and payments 65a3ef49 erase without asking whether money is open (hourly job, deletion
with 0 days, staff). The live version also erases suspended accounts and lets one staff member do it alone.
- **The proper repair** is in 39 (f696d989): it asks on all three ways. It still needs its full Postgres run.
- **The brake here** (`ERASURE_HOLD`, on by default in this compose file) stops all three and `purge_user` itself. It doesn't replace 39.
  Accounts whose date passes wait, so watch the number and any legal time limit. Set `ERASURE_HOLD=0` only with 39 live and the owner's word.
- When 39 is stacked, `request_delete` must keep both questions: `if grace == 0 and not held() and not LV.may_erase(db, u)`.

## 3. Before the deploy
1. The owner names the commit. It must contain this branch, have green full tests, and the open points of PREDEPLOY_LIST must be decided.
2. Repeat section 1. **Stop** if an account has a deletion date that is due, or if there is media, money or a user nobody expected.
3. Owner OK for the cost, then test a restore into a temporary RDS instance and remove it afterwards (its own OK).
4. Take an RDS snapshot (owner OK) and note its name. On the host, keep the old version:
   ```
   docker tag a5c567a225a0 vibeloop-prod-api:rollback-88abe86
   docker tag 26b699f2b499 vibeloop-prod-caddy:rollback-88abe86
   docker tag 1d21d550f64f vibeloop-prod-web:rollback-88abe86
   umask 077; mkdir -p ~/rollback-88abe86
   cp -a ~/vibeloop/deploy/production ~/rollback-88abe86/      # holds .env: stays on the host, mode 700
   ```
   A build overwrites `:latest`, so without these tags the old version is gone. No `docker image prune`.
5. Prepare the held copy of the old file, inside the saved folder:
   ```
   cd ~/rollback-88abe86/production && mkdir -p rollback     # put the two files of deploy/production/rollback here
   docker run --rm --entrypoint cat vibeloop-prod-api:rollback-88abe86 /app/app/routes_trust.py > rollback/routes_trust.hold.py
   sha256sum rollback/routes_trust.hold.py      # ba530016dabd…
   patch rollback/routes_trust.hold.py rollback/hold-88abe86.patch
   sha256sum rollback/routes_trust.hold.py      # 759d0a7aa181…
   chmod 644 rollback/routes_trust.hold.py
   ```
6. `S3_BUCKET` is set in the host's `.env`; `MEDIA_PUBLIC_BASE` there is ignored now. `ERASURE_HOLD`, `MEDIA_BACKEND` and
   `MEDIA_KEEP_LOCAL` must not be set there.

## 4. Deploy (only after "deploy")
1. Move `docker-compose.override.yml` out of the folder (section 1 says why). Check `docker compose config --services`: `worker` is listed.
2. Build only: `docker compose build`. Building needs memory: watch it; the old version keeps running.
3. S3 check with the new image, before anything is switched. It writes one small test object and deletes it. `--no-deps` and this
   command start no migration:
   ```
   docker compose run --rm --no-deps api python -m app.media_to_s3 --check
   ```
   It must say `PREFLIGHT PASSED`. If not, stop: nothing has changed for users.
4. If media exists by then, `--dry-run` first, then the copy, the same way. The volume is the same one, so nothing has to be moved.
5. `docker compose up -d`. The API runs the migrations, then the worker starts.
6. Check: API healthy; the worker's log says erasing is on hold (after its first hour); Admin → Vitals → media.storage healthy with 0 failed;
   memory with `free -m` and `docker stats` (stop and roll back if swap keeps growing); upload one test picture, open it, delete it, and
   see it gone from the bucket. Presigned links come from the bucket's own address, so test pictures and video in the web app too (no CORS is set).
7. Keep `MEDIA_KEEP_LOCAL=1`. Disk use grows with every upload. `0` is a later decision of the owner.

## 5. Codes by SMS and email (MSG91)
By dendo-93's report (30 Nov), the owner wants the same MSG91 setup on staging and production; nothing of it was checked here. After an approved
deploy, the owner enters the values in production Admin → Plugs, then real SMS and email codes are tested. `DEMO_OTP` stays 0. The live
image is from before phone login (#224). **Open risk:** the key is noted as exposed and not confirmed replaced; the owner has put that off.
Also by that report, the key allows 3.6.190.70 and 3.6.217.139: to be checked in MSG91. The key never goes into the repo, GitHub or a log.

## 6. Rollback
**A. Only S3 is the trouble:** put `MEDIA_BACKEND=local` in `.env`, then `docker compose up -d api worker`. This works without a copy back
only while `MEDIA_KEEP_LOCAL` has always been 1; otherwise run `python -m app.media_to_s3 --restore` first. Deletes still queued
for S3 (kv `s3_delete`) wait in local mode: note them, they must be finished later. Never empty the bucket.

**B. The new version is the trouble:** old code, newer database.
1. In the new folder, `docker compose stop api worker`. Nobody can use the app now.
2. Count the accounts with a deletion date again and write the number down.
3. In `~/rollback-88abe86/production`, without `--build`:
   ```
   docker tag vibeloop-prod-caddy:rollback-88abe86 vibeloop-prod-caddy:latest
   docker tag vibeloop-prod-web:rollback-88abe86 vibeloop-prod-web:latest
   docker compose -f docker-compose.yml -f docker-compose.override.yml -f rollback/docker-compose.rollback.yml up -d --no-build api web caddy
   docker compose -f docker-compose.yml -f docker-compose.override.yml -f rollback/docker-compose.rollback.yml rm -sf worker
   ```
   Those bring back the old build contexts' images only; the source next to them isn't used.
4. Check that erasing is paused: `docker compose … exec api grep -c "rollback hold (#388)" app/routes_trust.py` says 2.

The old image must never start with its own command: it runs `alembic upgrade head`, doesn't know the newer revisions and stops. To 302eed5f
there are 14 new migrations. They mostly add things, but `c1f3a5b7d9e2` changes the key of `search_history`, so saving a search can fail in
the old version, and what newer tables hold isn't shown or erased by it. **This mix hasn't been tested**; a later commit
brings more migrations and needs its own list. Don't run `alembic downgrade`: it would delete new data.

**C. The data itself is damaged:** restore the snapshot into a NEW RDS instance (cost and owner's OK), check it, then point `DB_HOST` at it. What
was written after the snapshot is lost. The damaged database is kept.

## 7. Not tested
The S3 check from the host, the real deploy, memory with the worker, rollback A, B and C, a restore, and the tests of this branch on Postgres.
