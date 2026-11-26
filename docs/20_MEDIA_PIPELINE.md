# 20 · Media pipeline

Status as of 26 Nov 2026, develop @ c8b5174. Covers upload, checks, storage, scanning, metadata stripping, video
render, serving and cleanup. Every row cites the file it was read from. Status words: VERIFIED (seen working on
staging), IMPLEMENTED_NOT_VERIFIED (code and tests exist, not checked on staging for this doc), PARTIAL, MISSING,
BLOCKED_EXTERNAL, UNKNOWN.

## 1. Stages at a glance

| Stage | Where | Status |
|---|---|---|
| Single upload `POST /media` (images, videos) | `backend/app/routes_media.py` | IMPLEMENTED_NOT_VERIFIED |
| Resumable upload `POST /uploads`, `PUT /uploads/{sid}/chunk`, `GET /uploads/{sid}`, `POST /uploads/{sid}/complete` | `backend/app/routes_uploads.py` | IMPLEMENTED_NOT_VERIFIED |
| Type check by magic bytes | `routes_media.sniff`/`sniff_video`; `routes_uploads.family` + `ALLOWED` + `EXEC_MAGIC` | IMPLEMENTED_NOT_VERIFIED |
| Size and length limits | `routes_media.py`, `routes_uploads.py` | IMPLEMENTED_NOT_VERIFIED |
| Storage on local disk (`MEDIA_DIR`) | `routes_media.py`; staging volume in `deploy/staging/docker-compose.yml` | IMPLEMENTED_NOT_VERIFIED |
| Object storage (S3) and CDN | none in code (no `boto`/S3 references in `backend/app`) | MISSING (planned in `docs/SCALING.md` §4.1) |
| Signed links | `routes_media._media_sig`, `signed_attachment`, `snap_link` | IMPLEMENTED_NOT_VERIFIED |
| Hash blocklist | `routes_trust.on_new_media`, `/admin/hash-blocklist` | IMPLEMENTED_NOT_VERIFIED |
| External scanner | `routes_trust.scan_media` (Scanner plug) | BLOCKED_EXTERNAL (needs a scanner URL configured in Plugs; whether one is configured on staging: UNKNOWN) |
| Metadata stripping (EXIF/GPS) | `backend/app/media_privacy.py` | IMPLEMENTED_NOT_VERIFIED (`backend/tests/test_media_privacy.py`) |
| Video duration probe | `routes_uploads.probe_duration`, `check_video_length` | IMPLEMENTED_NOT_VERIFIED |
| Video render worker + poster frames | `backend/app/render.py`, `backend/app/routes_render.py` | IMPLEMENTED_NOT_VERIFIED (`backend/tests/test_render.py`) |
| Audio | accepted by resumable uploads only | PARTIAL (stored and served as a download; no transcoding or probing found) |
| Image thumbnails / resizing | none found | MISSING (only video posters, from the render worker) |
| Serving and access control `GET /media/{name}` | `routes_media.serve`, `can_read_private` | IMPLEMENTED_NOT_VERIFIED |
| Cleanup of abandoned uploads | `routes_uploads.cleanup_abandoned`, called at startup in `backend/app/main.py` | PARTIAL (runs only at process start) |
| Retention / deletion of stored media files | not found | UNKNOWN |

## 2. Upload paths

**Single upload** (`routes_media.py`). Needs auth and the `upload_init` write bucket (60 per user, 600 per IP, per hour;
`backend/app/ratelimit.py`). The body is read up to 50 MB + 1 byte. Type comes from the first 16 bytes, never the file
name or Content-Type: JPEG, PNG, GIF, WebP for images; ISO-BMFF `ftyp` (mp4, or mov for brand `qt  `) and EBML (webm)
for video. Limits: **5 MB** per image, **50 MB** per video. Files get a random server-side name.

**Resumable upload** (`routes_uploads.py`). Up to **1 GB** (`MAX_UPLOAD`). Allowed extensions: jpg/jpeg/png/gif/webp,
mp4/mov/webm, m4a/mp3/ogg/wav, pdf, zip, docx/xlsx/pptx, txt. The extension and the magic bytes of the first chunk must
agree, and executables or scripts (`MZ`, ELF, `#!`, Mach-O, wasm) are rejected with 415 and an audit entry
(`upload.rejected`). At most **20** open sessions per user (`MAX_OPEN_SESSIONS`, else 429 with `Retry-After: 3600`).
Parts are written to `MEDIA_DIR/uploads/<sid>.part`. On complete, the file is moved to `MEDIA_DIR/<id>.<ext>`.
Client side: `mobile/src/lib/uploads.ts`, `mobile/src/lib/media.ts` (not reviewed line by line for this doc).

**Order on both paths:** store file, then `on_new_media` (hash blocklist and scan see the original bytes), then
`strip_file` (metadata removed, size updated).

## 3. Video length

Posts and Blinks allow videos of **60 s** at most (`MAX_VIDEO_SEC`, `check_video_length`). Duration comes from
`ffprobe` when installed, else from the duration the client declares (`routes_uploads.py`). `ffmpeg` is installed in
the API image (`deploy/Dockerfile` line 12), so on staging `ffprobe` is expected to exist; not checked on the host.

## 4. Storage

- `MEDIA_DIR` defaults to `backend/media`; staging sets `/var/lib/vibeloop/media` on the named Docker volume `media`
  (`deploy/staging/docker-compose.yml`).
- This is single-host only. `docs/SCALING.md` §1 and §4.1 record that the API cannot run on more than one machine until
  media moves to S3-compatible storage with a CDN. No S3 code exists today.
- Backups: `deploy/staging/backup.sh` exists; whether it covers the media volume is UNKNOWN (not read for this doc).

## 5. Signed links

- Chat attachments: `signed_attachment` adds `?exp=&sig=` (HMAC-SHA256 with `JWT_SECRET`, namespace `media:`, 32 hex
  chars). Expiry is bucketed to `MEDIA_LINK_TTL_SEC` (default 86400 s, `backend/app/config.py`; minimum 60) so URLs stay
  cacheable. They open outside the app without a bearer header.
- Snaps (view-once): `snap_link` gives a 60 s link in its own `snap:` namespace.
- Scanner fetch: `scan_media` gives the scanner a 600 s signed link.
- Note: links are signed with `JWT_SECRET`, so rotating that secret also invalidates all media links.

## 6. Scanning and hash blocklist

From `backend/app/routes_trust.py`:

- If `safety.hashBlocklist` is on and the file's SHA-256 is in `BlockedHash`, the upload is refused with **451**, and
  the server writes a `SpamFlag`, a critical incident and an audit entry (`media.blocked_hash`).
- If `safety.scanUploads` is on, the file is set `scan_status = "pending"` and a background thread calls the Scanner
  plug: `POST {mediaId, kind, mime, sha256, url}` → `{"verdict": "clean"|"block"|"review", "labels": [...]}`, 20 s timeout.
  `clean` releases it, `block` blocks it and flags the user, labels containing `csam`/`child` raise a critical incident
  and add the hash to the blocklist. If the scanner is unreachable the file stays pending for the manual queue.
- Admin: `GET/POST/DELETE /admin/hash-blocklist`; adding a hash also blocks existing matching files.
- Operations side: see `docs/22_TRUST_SAFETY_OPERATIONS.md`.

## 7. Metadata stripping

`backend/app/media_privacy.py`: JPEG, PNG and WebP metadata (EXIF/GPS and similar) are removed in pure Python. Videos
use `ffmpeg -map_metadata -1` with stream copy (no re-encode) when ffmpeg is installed; without it the video is kept
unchanged and that is logged. On failure the original is kept and a warning logged. GIF and audio stripping: not found
(UNKNOWN whether metadata survives).

## 8. Video render worker

`backend/app/render.py`, started as a thread in `backend/app/main.py`; switch `features.videoRender`.

- Each new video Drop gets a job in table `kv` (`ns="render"`, key = post id). Jobs are taken with
  `SELECT … FOR UPDATE SKIP LOCKED`, so several processes are safe.
- The worker applies trim and speed (0.5×–2×), re-encodes to H.264/AAC MP4 with `+faststart`, max 1280 px tall, and
  takes a JPEG poster frame. The original is never changed; the Drop switches to the rendered file only on success.
  Timed captions stay as overlay data with shifted timings.
- Limits: `RENDER_TIMEOUT_SEC` (default 300 s) per ffmpeg run, `MAX_ATTEMPTS = 3`, jobs stuck in `running` for over
  15 min go back to the queue (`requeue_stale`). The loop polls every 3 s.
- Without ffmpeg: job marked `skipped`, edits apply at playback.
- API: `GET /posts/{pid}/render` (author), `GET /admin/render`, `POST /admin/render/{pid}/retry` (`ops` permission).

## 9. Serving and access control

`GET /media/{name}` (`routes_media.serve`):

- The name must match a strict pattern and resolve inside `MEDIA_DIR` (no path traversal); otherwise 404.
- Private media (view-once, or non-public media granted to a chat) needs a valid signature, the owner's token, or
  membership of a granted conversation. View-once media is never opened via conversation membership. Failures return
  **404, not 403**, so existence is not confirmed.
- Media not yet `clean` is served only to those `can_view_held` allows (owner/moderators; function not read in detail).
- Headers: `X-Content-Type-Options: nosniff`, a sandboxed `Content-Security-Policy`, `Cross-Origin-Resource-Policy:
  same-site`. Cache: `no-store` for view-once, `private, max-age=3600` for private, `public, max-age=86400` for public.
- Anything other than image/video (audio, documents) is sent as `Content-Disposition: attachment` with a cleaned name.

## 10. Cleanup and retention

- `cleanup_abandoned` removes resumable sessions older than 24 h and their parts. It runs **only at startup**
  (`backend/app/main.py`), so a long-running process does not clean up between restarts. `docs/SCALING.md` §4.3 suggests
  moving it to a CronJob.
- Snaps are described as 24 h in `docs/API_V6_REALTIME_PARITY.md`; the code that deletes the file afterwards was not
  located: UNKNOWN.
- Files of deleted accounts: `purge_loop` in `routes_trust.py` erases accounts hourly; whether it deletes media files on
  disk is UNKNOWN.
- Rendered outputs and originals: both kept; no deletion of the superseded original found.

## 11. Open items

1. S3/CDN storage (MISSING) blocks running more than one API host.
2. Run `cleanup_abandoned` on a schedule, not only at startup.
3. Confirm media deletion for snaps, deleted posts and deleted accounts.
4. Configure and test a scanner on staging (BLOCKED_EXTERNAL).
5. Image thumbnails and audio metadata stripping (MISSING).
