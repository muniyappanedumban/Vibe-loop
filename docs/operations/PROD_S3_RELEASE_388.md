# Production on S3 without CloudFront: release and rollback (#388)

Prepared on 30 Nov 2026. **Nothing here has been run.** Every step needs the owner's "deploy", for one exact commit. No GitHub run before the
seed-password fix.

## 1. Facts read on 30 Nov (read only; read them again on the day)
| What | Found |
|---|---|
| Live version | 88abe86, image a5c567a225a0 of 27 Nov. No storage.py, no worker.py, no boto3: changing settings alone can't turn S3 on |
| Host | t3.small (1.9 GB, about 950 MB available), 20 GB disk free, metadata hop limit 2, Compose 2.40.3 |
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
- It is OFF where the variable isn't set; only this compose file turns it on. It holds the erasure of **accounts** only: files already queued for deletion in S3 (by
  earlier erasures or ordinary deletes) are still removed.
- Admin "purge due" says `erased: 0` while it holds, without the reason. With 0 days, the person's activity list says that it waits.
- **Before setting it to 0, count the accounts that are due:** all that still qualify can be erased in the next pass.
- When 39 is stacked, `request_delete` must keep both questions: `if grace == 0 and not held() and not LV.may_erase(db, u)`, after 39's `db.flush()` and
  `fresh_settings(whole=grace == 0)`. In `purge_due`: 39's `repair()` (with its try) FIRST, then the hold's return, then the due accounts. Otherwise the hourly end of
  live location shares and stored positions of people who are leaving doesn't run while the hold is on. In `privacy_act` the hold comes before `LV.reasons`;
  in `purge_user` before `LV.forget`. Read `purge_due` by hand, also where git shows no conflict. **Owed case:** held, a leaver without a list
  row, with an open share and a position: 0 erased, the row there, the share ended, the position gone.
- While it holds, failed steps of earlier erasures wait too (Safe Arrival watchers among them): watch Admin → purge-left.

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
   cd ~/rollback-88abe86/production && mkdir -p rollback     # put the four files of deploy/production/rollback here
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

**B. The new version is the trouble:** old code, newer database. **Not tested, so don't rely on it** until it has been rehearsed on a disposable
restored database, cut off from providers and without live credentials (owner's OK and cost first).
1. In the new folder, `docker compose stop caddy api worker`: **all three**. Nobody can use the app now. Check that all three have stopped.
2. **Wait more than 5 minutes after api and worker have stopped.** The old version doesn't look at what a code was made for: an unused code for a new phone
   number, step-up, registration or another device would open the account (worst: a mistyped new number). The longest life is
   5 minutes in 88abe86, 302eed5f and 65a3ef49 (`OTP_TTL_MS`; device codes 1 and 2). Read it again in the released commit. Then count, read only,
   the rows of `otp_requests` with a `code_hash`, no `used_at` and `expires_at` later than now: it must be **0**. Don't change rows.
3. Count the accounts with a deletion date, read only, and write the number down. **If it isn't 0, stop: the owner decides.** After a release with 39, the old
   version shows those people again and opens their shops and campaigns.
   **Privacy stop (R5).** The old version ignores newer limits on who may see something. With caddy, api and worker stopped, count read only:
   `live_events` with `audience <> 'everyone'`, also ended ones (the old start data lists them to everybody), and, after a release with 39, `sparks` with
   `include_ids IS NOT NULL OR hide_from IS NOT NULL`, **whatever their expiry** (old highlights show them without asking; waiting 24 hours isn't enough).
   Also count, with the queries of vibeloop2's list (ROLLBACK_B_PRIVACY_LIST, tried in the rehearsal first): accounts that are private only through Glow's
   switch (`social.privacy.privateAccount`: they become **public**), `settings.privacyRules`, Drops with an end date (KV `postExpiry`), partners without a yes (KV `collab`),
   and Lives with `status = 'stopped'` (their titles are listed again). Stricter rules that are only in code leave nothing to count, so **0 everywhere doesn't prove that B is safe.**
   If any of these isn't 0: **stop, don't start the old version; the owner decides, and a reviewed fix is needed.** Don't change rows.
   **These two aren't a full list.** Before the release, go through every migration and every new KV or settings rule since 88abe86 that limits who sees something (with
   the people who are leaving, above): the old reader, a read-only count, a stop. **Until that list is finished and reviewed, B must not be started.**
4. `rollback.sh` must be in `~/rollback-88abe86/production/rollback` (step 3.5). From there on it is the **only** way to use compose: it checks the held file
   and always uses the same project and three files. The host's compose must know `!reset` (2.40.3 on 30 Nov; not tried there, `check.py` shows it). Print only these fields (the whole output has secrets):
   ```
   cd ~/rollback-88abe86/production
   COMPOSE_PROFILES=later sh rollback/rollback.sh config --format json | python3 rollback/check.py
   ```
   `check.py` must end with `ALL OK`. Any other end, also an error, is a **stop**: nothing has been started.
5. Remove the worker and make sure that it is gone. One line at a time; a failed line is a stop:
   ```
   COMPOSE_PROFILES=later sh rollback/rollback.sh rm -sf worker      # the profile only for this line, never for up
   docker ps -a --filter label=com.docker.compose.project=vibeloop-prod --filter label=com.docker.compose.service=worker -q      # must print nothing
   ```
6. Start the API alone. Caddy stays stopped, so nobody reaches it yet:
   ```
   sh rollback/rollback.sh up -d --no-build --no-deps api
   sh rollback/rollback.sh exec api sha256sum app/routes_trust.py      # 759d0a7aa181…
   sh rollback/rollback.sh ps api      # must say healthy
   ```
   **If one check fails (also if `exec` can't run because the container restarts): `sh rollback/rollback.sh stop api`, and Caddy stays stopped.** The API checks the
   file's hash itself at every start, so its hourly job can't begin without it.
7. Only when the hash is right and the API is healthy:
   ```
   docker tag vibeloop-prod-caddy:rollback-88abe86 vibeloop-prod-caddy:latest
   docker tag vibeloop-prod-web:rollback-88abe86 vibeloop-prod-web:latest
   sh rollback/rollback.sh up -d --no-build --no-deps web caddy
   ```
   **Never start the new worker beside it:** the old version ignores `WORKER_MODE` and runs its jobs inside the API. A worker started through
   rollback.sh refuses. Watch the memory; that load hasn't been measured here.

**Media in B:** the old version has no S3 code and can't open files that aren't on the host. So B has A's condition: `MEDIA_KEEP_LOCAL` was always 1,
or `python -m app.media_to_s3 --restore` was run with the new image **before** the switch. What is deleted during the rollback stays in the bucket,
and the old version doesn't queue that; deletes queued before (`s3_delete`) wait too. The plan for going forward must put both right. Never empty the bucket.

What the old version doesn't do (read in the code, not run):
- Its own start command runs `alembic upgrade head`, doesn't know the newer revisions and stops. Don't run `alembic downgrade`: it would
  delete new data. To 302eed5f there are 14 new migrations, and a
  release with 39 (f696d989) adds `e9f1b3d5a7c8` (two nullable columns on `sparks`): 15. A later commit brings more and needs its own list.
- **Every search with `save=1` fails with a 500**, the whole answer and not only the saving (`c1f3a5b7d9e2` changed the key). Other searches
  work. The same words saved in both modules can be listed twice.
- A deletion with 0 days gets a 503 and isn't scheduled. Staff deletion gets a 503 too.
- Step-up, codes bound to one purpose and the other newer checks are gone. Newer tables aren't enforced, exported or erased. There are
  no refresh tokens, so people sign in again.
- **Going forward again needs its own reviewed plan.** The old version doesn't keep `email_verified` and `phone_verified` up to date, and the migration's
  update doesn't run twice. Don't set them for everybody: an old `verified` may not prove the current email.

**C. The data itself is damaged:** restore the snapshot into a NEW RDS instance (cost and owner's OK), check it, then point `DB_HOST` at it. What
was written after the snapshot is lost. The damaged database is kept.

**Also for the way forward after a release with 39:** the old version doesn't keep the `leaving` list (39's repair corrects it at the start), but a `purge_wait`
row can stay after a cancel, and a later money notice can then come up to 30 days late. A second deletion request in the old version moves the date and
adds another request. Check all three.

## 7. Not tested
The rehearsal of B uses the host's compose version and the real override's content, without live credentials. It must show: `!reset` works; a wrong or
missing held file stops the API before gunicorn; the worker refuses; the label check prints nothing; a failed check leaves api and Caddy
stopped; and how the old code runs on the newer database, with a followers-only Live and, after a release with 39, a chosen-audience Blink, live and
in a highlight.

The S3 check from the host, the real deploy, memory with the worker, rollback A, B and C, a restore, and the tests of this branch on Postgres.
