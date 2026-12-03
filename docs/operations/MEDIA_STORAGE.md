# Media storage — local disk or S3 (runbook)

Code: `backend/app/storage.py`, tool: `python -m app.media_to_s3`. Staging stays on local disk. Production moves to S3 only
after this PR is merged **and** the owner says "deploy".

## 1. How it works
- Every upload is processed on local disk first: blocklist hash, EXIF/GPS strip, probe, render, captions.
- In s3 mode, once the media row is committed, the file is copied to `s3://$S3_BUCKET/media/<id>`. The size is checked, and
  only then is the local copy removed. Files over `S3_SYNC_MAX_MB`, and anything S3 refused, wait on disk. The **storage**
  background loop retries them every 5 s, so an S3 outage never fails an upload.
- `GET /media/<id>.<ext>`:
  - same access checks as before;
  - served from disk while the file is still there;
  - otherwise a 307 redirect to a presigned S3 URL (10 min public, 5 min private, ≤ 60 s for view-once);
  - held media, the scanner, and bearer-token reads stream through the API instead.
- Erasure deletes the local file and the object (every version when `S3_VERSIONED=1`). A delete S3 refuses is queued
  (`kv` ns `s3_delete`) and retried by the sweep.
- CloudFront (`MEDIA_PUBLIC_BASE`) is **not used yet** (AWS account verification pending). Leave it empty.

## 2. Production env block (api **and** worker)
```
MEDIA_BACKEND: s3
MEDIA_DIR: /var/lib/vibeloop/media        # shared volume between api and worker (already in compose)
S3_BUCKET: vibeloop-prod-media-012457436392
S3_REGION: ap-south-1
S3_VERSIONED: "0"                          # "1" only if bucket versioning is turned on
MEDIA_KEEP_LOCAL: "1"                      # step 1: mirror only (instant rollback); set "0" after a day of clean sweeps
MEDIA_PUBLIC_BASE: ""                      # CloudFront blocked: must stay empty
```
The worker must run loops (`WORKER_MODE` default in the worker service) so that the **storage** sweep runs.
EC2 instance metadata hop limit must be 2 for containers to get role credentials.

## 3. Switch-over (one time, after "deploy")
1. Preflight, inside the api container. It must print `PREFLIGHT PASSED`.

   ```
   docker compose exec api python -m app.media_to_s3 --check
   ```
2. Copy the existing media while the backend is still local. Run the dry run first, then the copy. Re-running is safe.

   ```
   docker compose exec api python -m app.media_to_s3 --dry-run
   docker compose exec api python -m app.media_to_s3
   ```
3. Set the env block above with `MEDIA_KEEP_LOCAL=1`, deploy, and watch Admin → Vitals → media.storage. It must be
   `healthy: true` with `sweep.failed: 0`.
4. After one clean day, set `MEDIA_KEEP_LOCAL=0` and redeploy. The sweep then removes the local copies that are verified in S3.

## 4. Rollback
- **While `MEDIA_KEEP_LOCAL=1`:** set `MEDIA_BACKEND=local` and redeploy. Every file is still on disk.
- **After eviction:** restore first, then switch back:

  ```
  docker compose exec api python -m app.media_to_s3 --restore
  ```

  This downloads every object under its original `<id>.<ext>` name. Then set `MEDIA_BACKEND=local`.

## 5. Backup
- **S3:** objects are SSE-encrypted and 11-nines durable. Protecting against deletion needs bucket versioning plus a
  noncurrent-version lifecycle rule (e.g. 30 days). That is an AWS change with storage cost, so it needs the **owner's OK**.
  If it is turned on, set `S3_VERSIONED=1` so that erasure also removes old versions (DPDP).
- **Staging (local mode):** media is on the host volume only. The DB backup does not include it. vibeloop1 owns that
  runbook item.

## 6. Alert `media_storage`
It fires when the bucket is unreachable, the sweep keeps failing, or erasure deletes stay queued for more than 15 min.
Check in this order:
1. Admin → Vitals → media.storage.
2. `python -m app.media_to_s3 --check` (credentials or role, bucket policy, hop limit).
3. Disk space on `MEDIA_DIR`: files pile up there while S3 is down.

## Virus check of shared documents (OFF)

Set `CLAMD_ADDR=host:port` on the API to have PDFs, Office files, archives and text files checked by ClamAV when an upload finishes. clamd has no password: keep it on the private network. `CLAMD_MAX_MB` (25) must not exceed clamd's `StreamMaxLength`; larger files are let through and noted in the audit log as `upload.not_scanned`. Before switching it on, raise both together to cover normal documents (100 MB, say), check that such a file takes under 15 seconds, and have the app say that a larger file wasn't checked. While the scanner is down, documents can't be sent (photos and videos can). To turn it off, remove `CLAMD_ADDR` and restart.

## Positions in older files (OFF; the owner decides whether this ever runs)

Uploads lose the position of where they were made. Files uploaded before that can still have one. `app/media_positions.py` finds and cleans them; nothing calls it.

1. Count, changes nothing: `docker compose exec api python -m app.media_positions`. With S3 this downloads every file once (traffic costs money): try `--limit 500` first.
2. With the owner's word: `docker compose exec -e MEDIA_POSITIONS_APPLY=1 api python -m app.media_positions --apply`. It cleans 50 files and stops; run it again to go on. `--status` shows how far it is, `--again` retries what failed.
   After the final batch, run `--apply` once more: a file whose owner deleted their account at the very moment it was cleaned is only removed by the next run.
3. Each copy is checked before it takes the place of the original. After that the original is gone, except in a bucket with versioning: there the old version stays, position included, until a lifecycle rule deletes it.
