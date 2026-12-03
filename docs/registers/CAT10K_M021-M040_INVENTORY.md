# CAT10K modules M021–M040 — inventory (vlq #261, vibeloop6, 28 Nov 2026)

Status per module after checking develop and every open PR. Status values: EXISTS, PARTIAL, MISSING, DUPLICATE, N/A, NEEDS OWNER.
Every entry built here checks its catalogue switch (`catalog10k.require_on` / `on()`); IDs = (m-1)*100 + (a-1)*10 + p.

| Module | Status | Where |
|---|---|---|
| M021 Voice messages | EXISTS (voice notes, waveform, playback rate in app) / PARTIAL (voice draft, per-chat playback speed are app-only) | routes_chat kind=voice; mobile chat; Voice Moods #320, Voice Blinks #356 |
| M022 Media sharing | EXISTS (upload quality, captions, crop, view-once) | mobile/src/lib/uploadQuality.ts, media.ts; group files list in #438 |
| M023 Storage | DONE in #433 (large/duplicate finder, warning, per-chat auto-download) + existing Hush storage; per-chat breakdown = curated #078 in #428 | storage_tools.py |
| M024 Notifications | DONE in #434 (priority contacts, mention-only, sound/vibration, Glow digest); categories + quiet hours existed; mute-until/pause = #428 | notif_rules.py, push.py |
| M025 Focus modes | DONE in #427 | focus_modes.py |
| M026 Privacy | DONE in #436 (per-contact/per-chat exceptions); global switches + /me/privacy/dashboard existed | privacy_rules.py |
| M027 Security | EXISTS (2FA, recovery codes, sessions, events, new-device alerts) + trusted devices in #440; checkup = Vibe Shield #358 (not duplicated); passkeys NEEDS OWNER (WebAuthn) | routes_security.py, trusted_devices.py |
| M028 Private chats | DONE in #439 (server-enforced lock, opt-in) — app must send X-Private-Unlock + PIN prompt on 423 | private_chats.py |
| M029 Groups | EXISTS routes_groups (roles, purpose, admins-only, approval); extras in #438 (labels, files, expiring invites) | routes_groups.py, group_tools.py |
| M030 Moderation | slow mode + reports = #428; extras in #438 (keyword filter, mute, restriction, notes, log) | group_tools.py |
| M031 Channels | EXISTS | models_channels.py, routes_addons_b10 |
| M032 Stories | EXISTS (status, replies, viewers, highlights, privacy) | routes_chat /status, flags_enforce |
| M033 Calls | EXISTS (calls, group calls; raise hand #319, call link #353) | calls.py |
| M034 Video calls | PARTIAL — background blur / virtual background / PiP are device features; nothing server-side to add | connect.py |
| M035 Calendar | DONE in #429 | planner.py |
| M036 Tasks | DONE in #429 | planner.py |
| M037 Notes | DONE in #431 | notes.py |
| M038 Timers | DONE in #429 | planner.py |
| M039 AI assistance | NEEDS OWNER — needs a paid AI provider; Saathi assistant (#367) is grounded/read-only without one | — |
| M040 Languages | EXISTS (app language, i18n packs); chat translation NEEDS OWNER (paid translation provider) | i18n_admin.py |

## Remaining (not done by #261)
- App screens for M023–M038 server features (all endpoints are live behind switches; no UI yet).
- Owner decisions: AI provider (M039), translation provider (M040), passkeys (M027).
