# 31 · Decisions, assumptions and blockers

## Decisions
| Date | Decision | Why |
|---|---|---|
| 25 Nov | Staging only. Production, app stores and real money are out of scope until the owner authorises them | Owner instruction + v7 safety boundaries |
| 25 Nov | Three parallel sessions + vlq queue/locks + migration token + coordinator merges | Avoid collisions and duplicate work |
| 25 Nov | Local CI fallback (exact `ci.yml` commands, merge trains) while GitHub Actions billing is blocked | Keep shipping without bypassing tests |
| 26 Nov | Maker-checker second approver = a staging test account (owner choice) | Owner answer |
| 26 Nov | Location rounded to ~1.1 km by default; Orbit Map off until sign-off | v7 §12 privacy |
| 26 Nov | Group calls use mesh WebRTC for ≤4 people now; an SFU later | Works with existing TURN; SFU needs new ports |
| 26 Nov | Ads never in Hush, calls or Vault; teens get contextual ads only; personalisation opt-out | v7 §11 |
| 26 Nov | E2EE wording limited to what exists (1:1 NaCl box, no forward secrecy, groups not encrypted, review pending) | v7 §13 truthfulness |
| 26 Nov | Public site is server-rendered, no JS. Profiles indexable only by opt-in; teens never. AI search bots allowed, training bots blocked by default | SEO/GEO + privacy |
| 26 Nov | Photo EXIF/GPS stripped losslessly on upload; scans see the original bytes | Privacy (dendo-ea audit F4) |
| 26 Nov | PUT /settings drops server-owned keys instead of rejecting | Older apps echo whole settings objects |

## Assumptions
- India-first: INR, IST display, en-IN. Other markets are config layers that already exist but are not configured.
- The staging EC2 size (2 vCPU / 1.9 GB) is for testing only. Measured ceiling is about 20–25 req/s (`SCALING.md §2b`).
- The demo/seed data on staging is labelled and can be removed (`/admin/demo/clear`).

## Blockers (owner)
See `OWNER_REQUESTS_TRACKER.md` → "Owner actions needed". In short: GitHub Actions billing; AWS TURN/SFU ports; Google
Maps key; payment provider keys; MSG91 + DLT; public domain + DNS + Search Console; Sentry DSN and S3 (optional);
production environment; legal review; independent crypto review.
