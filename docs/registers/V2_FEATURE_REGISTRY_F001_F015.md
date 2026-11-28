# V2 feature registry F001–F015 (Glow discovery) — mapped to existing code (vlq #349, 28 Nov 2026)
Source rows: .coord/OWNER_SPEC_V2_FEATURE_REGISTRY.md (owner's verbatim F-table, added later the same day). Rule: reuse existing keys, new features default OFF, nothing invented.

| F | V2 key | Existing switch / code it maps to | Status |
|---|---|---|---|
| F001 | glow.discovery.mood | `features.moodDiscovery` (OFF) · GET /discovery/moods, /discovery/mood?key= finite list · app Mood screen · admin mood labels/categories/weights | BUILT |
| F002 | glow.discovery.timebox | `features.timeBox` (OFF) · GET /discovery/timebox finite list · app TimeBox screen · admin Glow Discovery | BUILT |
| F003 | glow.trails | `features.loopTrails` (OFF) · /trails kind=trail: ordered own Drops, resume, completion rule (all/percent) · app Trails/TrailView/TrailNew | BUILT |
| F004 | glow.local | Places + Nearby (`features.places`, routes_places.py, Nearby.tsx) | MAPPED (reuse key) |
| F005 | glow.spaces | Towns/Hoods communities (`features.towns`) | MAPPED (reuse key) |
| F006 | glow.pulse | `features.loopPulse` (OFF) · GET /discovery/pulse?state= ranked by distinct valid commenters in window; held/own/new-account comments excluded; minCommenters floor · app Pulse | BUILT |
| F007 | glow.passport | Creator Passport (vlq #331, vibeloop3) — own switch there, OFF | IN PROGRESS elsewhere |
| F008 | glow.questions | `features.communityQuestions` (OFF) · /asks kind=question, votes, video answers, quotas, admin hide · migration e7f9b1d3c5a8 | BUILT |
| F009 | glow.moments | `features.momentCards` (OFF) · POST /posts/{id}/moment: timestamp link (anyone) or excerpt (author only, ≤ admin max s); nothing copied, plays the original from ?t= · Drop page share card | BUILT |
| F010 | glow.digest | `features.dailyDigest` (OFF, opt-in) · /me/digest prefs (IST hour from admin list, categories) · /me/digest/today finite once a day · POST /admin/glow/digest/run for a scheduler | BUILT (needs a scheduler for the notice; pull works without) |
| F011 | glow.skills | `features.skillJourney` (OFF) · same model kind=skill, admin categories, 'progress only — not a certificate' | BUILT |
| F012 | glow.requests | `features.creatorRequests` (OFF) · /asks kind=request to a creator, one vote each, creator answers with a Drop · same table | BUILT |
| F013 | glow.focus | `features.focusViewing` (OFF) · viewer Focus toggle (Drift, Drop page) hides admin-listed panels: counts, sound, products, reaction strip, optional sponsored | BUILT |
| F014 | glow.premiere | `features.communityPremiere` (OFF) · /premieres: own public video, server-clock sync (no socket), viewer cap, slow-mode chat, host/moderator hide, OFF reads as ended · app Premieres/PremiereView | BUILT |
| F015 | glow.reset | `features.discoveryReset` (OFF, shortcut only) · POST /me/discovery/reset {history|interests|notInterested|all} · statutory DELETE /me/recommendation-history always on | BUILT |

All 15 rows: 12 built here behind their own OFF switch; F004 Local → `places`, F005 Spaces → `towns` (existing keys, aliased in the registry #496); F007 Passport → vibeloop3 #331.
