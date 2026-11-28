# V2 feature registry F001–F015 (Glow discovery) — mapped to existing code (vlq #349, 28 Nov 2026)
Source: .coord/OWNER_SPEC_INDIA_ORIGINAL_VIDEO_PLATFORM_V2_2026-11-28.md §0.3 lists only the keys; the owner's per-row text
(purpose, flow, limits) was not saved by any session. Rule: reuse existing keys, new features default OFF, nothing invented.

| F | V2 key | Existing switch / code it maps to | Status |
|---|---|---|---|
| F001 | glow.discovery.mood | content prefs + Feed Dial (`features.feedDial`, content_prefs.py) — mood-based discovery only if the owner's text says so | NEEDS OWNER TEXT |
| F002 | glow.discovery.timebox | Wellbeing daily limit / breaks (`features.wellbeing`, routes_wellbeing.py) | MAPPED (reuse key) |
| F003 | glow.trails | none (routes_micro "trail" is unrelated) | NEEDS OWNER TEXT |
| F004 | glow.local | Places + Nearby (`features.places`, routes_places.py, Nearby.tsx) | MAPPED (reuse key) |
| F005 | glow.spaces | Towns/Hoods communities (`features.towns`) | MAPPED (reuse key) |
| F006 | glow.pulse | creator Pulse analytics exist (pulse.py) — a discovery "pulse" is undefined | NEEDS OWNER TEXT |
| F007 | glow.passport | Creator Passport (vlq #331, vibeloop3) — own switch there, OFF | IN PROGRESS elsewhere |
| F008 | glow.questions | none (Q&A stickers on Blinks only) | NEEDS OWNER TEXT |
| F009 | glow.moments | Hush Moments (vlq #335, vibeloop2) is Hush; a Glow "moments" surface is undefined | NEEDS OWNER TEXT |
| F010 | glow.digest | none (email/push digests not built) | NEEDS OWNER TEXT |
| F011 | glow.skills | professional profiles (#277) — "skills" discovery undefined | NEEDS OWNER TEXT |
| F012 | glow.requests | none (follow/friend requests are a different thing) | NEEDS OWNER TEXT |
| F013 | glow.focus | Focus modes (`features.focusSwitch`, focus_modes.py) | MAPPED (reuse key) |
| F014 | glow.premiere | none (scheduled posts exist; a premiere/watch-together launch is undefined) | NEEDS OWNER TEXT |
| F015 | glow.reset | Not interested + feed reset (`features.notInterested`, routes_ranking.py) | MAPPED (reuse key) |

5 mapped to existing keys (no new switch needed), 1 in progress elsewhere, 9 blocked on the owner's row text.
