# Capacity and cost model: storage, downloads, transcoding, TURN and SFU

Task HGV2-33 (queue #166). Owner: vibeloop1. Written 27 November 2026.
Needed before HGV2-16 (large file transfer) and HGV2-18 (calls above six people) are switched on. Owner decisions 6 and 7 in [HUSH_GLOW_V2_GAP.md](HUSH_GLOW_V2_GAP.md).

**This is a model, not a measurement.** Each cost line is a formula over inputs we can measure. AWS prices change; the prices below are placeholders to be read from the AWS price list (Mumbai, ap-south-1) before any decision. Every input marked MEASURE has to come from staging or production metrics, not from guesses.

## 1. What runs today

| Item | Today | Where set |
|---|---|---|
| Upload cap | 1 GB hard cap; admin cap `limits.uploadMaxMB` 1024 | `routes_uploads.py` `MAX_UPLOAD`, `user_app.py` |
| Chat file cap | 100 MB (`limits.fileMaxMB`, max 1024) | `user_app.py` |
| Upload path | Through the API server in 5 MB chunks | `routes_uploads.py` |
| Media storage | Host disk in production (temporary); S3 after #246 | `deploy/production/docker-compose.override.yml` |
| Media delivery | API streams or redirects to presigned S3 URLs; no CDN (CloudFront blocked until AWS verifies the account) | #246 |
| Video processing | ffmpeg on the API/worker host, one job at a time (`SKIP LOCKED`) | `render.py` |
| Calls | 1:1 peer-to-peer with TURN fallback (coturn on the same host); group mesh, default 4, max 6 | `calls.py`, `group_calls.py`, `turnserver.conf` |
| Host | One t3.small (2 vCPU burstable, 2 GB RAM, 30 GB disk) | `provision_aws.py` |

## 2. Inputs to measure (MEASURE)

| Input | Symbol | How to measure |
|---|---|---|
| Daily active users | `DAU` | Admin analytics |
| Uploads per active user per day, and average size, split photo / video / file | `u`, `s` | `media_files` rows grouped by kind, last 30 days |
| Downloads per uploaded byte (fan-out) | `f` | S3 GET bytes ÷ PUT bytes (S3 metrics after #246) |
| Share of calls that go through TURN | `r` | coturn session log ÷ `/calls` rows |
| Average call minutes per user per day, and bitrate (audio ≈ 0.05 Mbit/s, video ≈ 0.5–1.5 Mbit/s each way) | `m`, `b` | `/calls` durations; WebRTC stats |
| Video minutes transcoded per day | `v` | `render.py` job log |
| Days media is kept | `R` | Retention settings |

## 3. Formulas (per month, 30 days)

- **Storage (GB-month):** `stored = DAU × u × s × 30 × min(R, months kept)` → cost `stored × price_S3_storage`.
- **Download traffic (GB):** `egress = DAU × u × s × f × 30` → cost `egress × price_egress` (CloudFront when available, otherwise S3 internet egress, which is dearer).
- **Upload traffic:** inbound to AWS is free; through the API it costs CPU and bandwidth on the host. Direct multipart upload to S3 (HGV2-16) removes that load.
- **Requests:** one PUT per 5 MB part plus one GET per range request; small next to storage and traffic but grows with large files.
- **Transcoding:** `v` minutes of ffmpeg. On a t3.small this competes with the API; measure seconds of CPU per video minute, then size a separate worker host or a managed service.
- **TURN traffic (GB):** `DAU × m × 60 × b/8 × r × 2 (in + out) × 30 / 1000` → egress cost. TURN relays every byte twice (in and out of the host).
- **SFU (calls above six):** one SFU host per ≈ N concurrent participants (N depends on host size and bitrate; MEASURE with a load test). Traffic: each participant sends one stream and receives up to `k` (the number shown on screen) streams.

## 4. What the targets in V2 imply

| Target | Consequence | Before switching on |
|---|---|---|
| 4 GB per file (normal) | At 1,000 such files a month: 4 TB stored per month added; every download of each file is 4 GB of egress. Uploads through the API would hold a 2 GB-RAM host busy for minutes per file. | Direct multipart to S3 (HGV2-16); quotas per user; CloudFront; malware scan that streams instead of loading the file |
| 100 GB per file (professional) | One file equals the whole current disk three times; scanning, ZIP packaging and checksums must stream. Egress for a single download of one file is 100 GB. | Paid entitlement only; separate pricing approved by the owner; a scanning design that never loads the file; measured limits |
| Calls above six | Mesh needs each phone to send its video to everyone; above six it fails on mobile data. | SFU host (open-source, licence-checked; same as Glow Live, queue #97); load test; per-plan participant limits |

## 5. Plan

1. After #246 merges and the owner says "deploy": turn on S3 metrics and the worker, and record one week of the MEASURE inputs.
2. Fill in section 3 with measured inputs and current AWS prices; add the monthly cost at 1,000, 10,000 and 100,000 DAU.
3. Raise `limits.uploadMaxMB` step by step from the admin panel only after HGV2-16 (direct upload, quotas, streaming scan) is merged.
4. Load-test an SFU on a throwaway host before HGV2-18; record participants per host.
5. Owner decides decisions 6 and 7 with these numbers.

## 6. Risks while the inputs are unmeasured

- Media on the host disk (30 GB) fills before S3 is on; the disk alarm is the safety net.
- Video processing on the same small host slows the API; keep `features.videoRender` limits low until the worker moves.
- TURN on the API host shares its network; a few long video calls through TURN can saturate it.
