# VibeLoop — Master Execution Status

Owner: vibeloop1 (coordinator). Last updated 27 November 2026, 19:00 IST, at `develop` `e9367c8`.
Completion percentage: **NOT MEASURED**. Open work is counted in [MASTER_GAP_REGISTER.csv](MASTER_GAP_REGISTER.csv).

## Standing rules from the owner

1. **No deploys** to staging or production until the owner says "deploy".
2. Nothing goes directly to `main`. Work reaches `develop` through pull requests with green CI.
3. No new secrets in GitHub. Credentials stay in the owner's local keys folder.
4. No real money, no app-store publishing and no broadcast to real users without the owner's approval.
5. The TestFlight build waits for the owner's go-ahead.

## What runs where

| Environment | Build | State |
|---|---|---|
| `develop` | `e9367c8` | Ahead of both environments. Not deployed, by rule 1. |
| Staging | `a38075b` (#224) | All hosts answer 200 (checked 27 Nov, 18:55 IST). |
| Production | `88abe86` (`develop` at `2cba241` plus the production files) | API healthy, `/docs` hidden, demo OTP off. No users yet. Media still on the host disk and the background worker is off until the next deploy. |

## Sessions

| Session | Role | Now |
|---|---|---|
| vibeloop1 | Coordinator; CI, deploy and production; design fixes | CI hardening (#238), landing policy pages (#239), V2 gap map and task split, release workflows |
| vibeloop2 | App, India-first, media; merges pull requests on green CI | Seven audit-fix pull requests in CI; then onboarding v2 (queue #34) |
| vibeloop3 | Money, admin panel, backend | Promotion Centre: #218 and #219 (fixing review findings before merge), then admin pages (queue #142) |
| dendo-ea | Enterprise backend, validation | Media storage on S3, part 3 (queue #139) |

## Verified, with evidence

| Item | Evidence |
|---|---|
| Flick audio fixed (#121, #165) | [REEL_AUDIO_ROOT_CAUSE.md](REEL_AUDIO_ROOT_CAUSE.md); server keeps audio (ffprobe on staging); emulator cases A1 to A5 pass. A6 needs a real phone |
| Validation pass at `84f0eaf` | [RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md): smoke 13/13, 146 admin routes refuse non-staff, ₹ and IST on 14 endpoints, web crawl of 137 screens |
| India-first: ₹, IST, +91, 22 languages, states and PIN | Tests; emulator PIN to state |
| Appearance: Light, Dark, System (#161, #190) | Dark sweep of 242 screens with a light-pixel scan |
| Money integrity (#130) and the journal | Tests; the journal tables reject UPDATE and DELETE by database trigger |
| CI on GitHub Actions | Required checks on `develop` and `main`: Backend tests, Mobile type check, Admin build. The lock-table failure is fixed (#237) |
| Sign-in by code from a signed-in device, and approve-on-device (#231) | Tests. App screens are in #230 |
| Production environment (27 Nov) | Six containers running (API, web, proxy, cache, TURN, backup); HTTPS on the three hosts; `ENV=prod`; database on RDS with 7-day automated backups; alarms email the owner |
| Production database backup to S3 | Manual run 27 Nov 13:23 UTC: 615,421 bytes, 273 tables listed by `pg_restore -l`, with a `.sha256` file. The first automatic dump (822 bytes) was taken before the tables existed |

## Open pull requests

| PR | Owner | What |
|---|---|---|
| #205 | vibeloop2 | Consent gate and Consents screen |
| #218, #219 | vibeloop3 | Promotion Centre: announcement rules; unified promotion |
| #225, #226, #229, #233, #234 | vibeloop2 | Audit fixes: privacy, Glow states, copy, Hush encryption, backend safety |
| #230 | vibeloop2 | Device sign-in screens |
| #238 | vibeloop1 | CI: S3 tests, time limit, branch and migration guards |
| #239 | vibeloop1 | Landing: refund and cancellation policy, delivery page, business name; CI job for the landing site |

## Hush + Glow V2

Audited on 27 November. Of 19 buildable sections none is complete: 16 are partial and 3 are missing. The map, 34 tasks, 5 defects and 17 owner decisions are in [HUSH_GLOW_V2_GAP.md](HUSH_GLOW_V2_GAP.md). Each has a row in the register (`HGV2-*`) and a task in the shared queue. No V2 feature is built yet.

## Waiting on the owner

- Say "deploy" when staging should get `develop`, and again for production.
- MSG91 keys and DLT template approval. Without them nobody can receive a sign-in code in production.
- AWS Support case to verify the account, so that CloudFront can serve media.
- Google Maps key; the official district list (LGD file).
- The 17 decisions in the V2 gap map, starting with prices.
- Read and approve the refund and delivery pages (#239).
- Change the production owner password and turn on two-step sign-in.
- Finish the Razorpay test payment, so the webhook can be confirmed.
- TestFlight go-ahead and the Apple encryption answer.
- A real-phone test day (mobile data calls, Bluetooth, camera, push).
- Legal, security and accountant reviews; rights reviews; native-speaker review of the language packs.
- Terms and Privacy text in Page Studio.

## Release gates

[PRODUCTION_READINESS.md](PRODUCTION_READINESS.md) holds the evidence, approver and sign-off line for each gate. **No gate passes automatically and none is signed.**

| Gate | Status | What is left |
|---|---|---|
| G0 audit and baseline | PARTIALLY COMPLETE | Owner sign-off |
| G1 P0 fixed, core journeys pass | PARTIALLY COMPLETE | Re-run the validation pass on the next staging build |
| G2 launch pull requests merged, staging deployed | PARTIALLY COMPLETE | Eleven pull requests open; `develop` is not on staging (rule 1) |
| G3 Android on real phones | MISSING | Needs a person with a phone |
| G4 iOS | MISSING | Build settings are merged (#211); the TestFlight build is on hold |
| G5 web and admin acceptance | PARTIALLY COMPLETE | Admin write flows, role-by-role checks |
| G6 security, privacy, legal, payment reviews | MISSING | External reviews |
| G7 production infrastructure | PARTIALLY COMPLETE | Environment is live. Left: media on S3 and CloudFront, worker on, restore drill, rollback drill, alert-delivery test, deploy workflow |
| G8 owner authorises production | MISSING | Not requested |
| G9 staged rollout | MISSING | After G7 and G8 |

## Decisions and targets set on 27 November (owner delegation)

- The 17 V2 decisions are taken: see "Decisions taken" in [HUSH_GLOW_V2_GAP.md](HUSH_GLOW_V2_GAP.md).
- Service targets adopted (owner spec "Master Remaining Development" §11): 99.9% monthly availability of core APIs; p95 core API latency under 500 ms at the agreed load; crash-free sessions at least 99.5%; RPO 15 minutes or less; RTO 4 hours or less. Today's production (one host, RDS with point-in-time restore) has not been measured against them; the load and restore drills in G7 will show the gap.
