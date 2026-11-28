# NOTIFICATION_MATRIX — India-only admin spec §11 (vibeloop4, vlq #315, 28 Nov 2026)

| # | Requirement | Status | Where / test |
|---|---|---|---|
| 1 | Categories | VERIFIED | `push.CATEGORY` (messages, calls, social, money, location, account) = Android channels |
| 2 | Per-category consent incl. marketing | VERIFIED for push (`/me/push-prefs`) · IN PR #306 marketing consent for campaigns | in-app notices are not filtered by category (by design: the inbox keeps the record; push is what interrupts) |
| 3 | Quiet hours | VERIFIED | `push.in_quiet_hours`; bedtime in wellbeing |
| 4 | Frequency caps | VERIFIED (this branch) per person/day for social & marketing pushes (`limits.pushDailyCapSocial`); messages, calls, money, account, location never capped | `test_notify_guard.py` · per-campaign caps: campaigns are one send per audience (no repeats) |
| 5 | Dedupe / grouping | VERIFIED | `notice_grouping.py` (Quiet Stack); `test_notice_dedup.py` |
| 6 | Separate delivery states | VERIFIED sent/failed/skipped + **sandboxed/capped** (this branch) · IN PR #382 accepted vs confirmed vs failed vs skipped-with-reason report | a device-level "permission off" state isn't reported by Expo → shown as "no receipt" |
| 7 | No live sends when testing | VERIFIED (this branch) | `safety.pushSandbox` (or env `NOTIFY_SANDBOX=1`): every push logged as `sandboxed`, nothing reaches a phone — turn on for staging |
| 8 | Composer targeting by zone/state/district/PIN | PARTIAL · IN PR #435 (district + PIN) | map-zone targeting can call `zone_shapes.zones_at` once a consented location exists |
| 9 | Emergency stop | IN PR #412 | `reach_stop.py` |
| 10 | Delivery reports | IN PR #382 (+ #326 dead-letter) | |
| 11 | Templates + localisation | VERIFIED (this branch) | `PUT /admin/notify/templates/{key}` with per-language variants (22 Eighth Schedule languages + en); campaigns from a template; each person gets their app language, else English; `test_campaigns::test_templates_and_languages` — no machine translation |
| 12 | Audit of sends | VERIFIED | `campaign.sent` audit, four-eyes send (`test_campaigns.py`) |
