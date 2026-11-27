# VibeReach: discovery, what exists vs. what's needed

VibeReach is the name for everything that helps a post, person, sound or place get found. This doc checks the existing code against the VibeReach list and marks each row:

- **VERIFIED**: backend + app wired, and seen working (crawl, emulator or tests).
- **PARTIAL**: exists, but only one side is wired or it's a weaker version.
- **MISSING**: not in the code.

No canonical VibeReach list was found in the repo, so the list below is built from the owner's discovery asks (search, tags, sounds, places, trending, Why this post) plus the standard discovery surfaces. Ranking details are in `14_PULSE_SCORE_AND_VIRAL_ENGINE.md`.
Audit: vibeloop2, 2026-11-27, develop after #156.

## 1. Feeds and ranking

| # | Capability | Status | Evidence | Next |
|---|---|---|---|---|
| R1 | For You ranked feed (recency, relationship, interaction, category, engagement, completion; diversity) | VERIFIED | `ranking.py`, `GET /feed/v2?mode=foryou`, app `Social.tsx` FEEDS; smoke "feed" PASS (#156) | — |
| R2 | Trending (48 h window, same for everyone) | VERIFIED | `feed/v2?mode=trending`; Hub tab | — |
| R3 | Circle / Fresh / Mood / Interests modes | VERIFIED | `feed/v2` modes; Hub chips | — |
| R4 | Stable paging (snapshot `t0` in the cursor) | VERIFIED | doc 14 §1 | — |
| R5 | Why this post (reason codes: relationship, interaction, category, engagement, recency, completion, boost, popular) | VERIFIED | `GET /posts/{id}/why`, Why sheet (#116) | — |
| R6 | Not interested (post / author / topic) | VERIFIED | `POST /posts/{pid}/not-interested`, ranking NI filters | — |
| R7 | Feed Dial (Friends↔Discover, Calm↔Hype, boosts on/off) | VERIFIED | `feedDial` flag, `Signature.tsx`, `Social.tsx` | — |
| R8 | Safety hold (posts with ≥3 open reports leave ranking) | VERIFIED | `ranking.py` `safetyReportThreshold` | — |
| R9 | Spark Boost (paid/awarded reach, always labelled) | VERIFIED | `spark_boost.py`, `Boost.tsx` (#101) | — |
| R10 | New-creator / cold-start boost | MISSING | no newcomer term in `ranking.py` | Small exploration slot for authors with < N posts |
| R11 | Flicks-specific ranking (watch time, completion) | PARTIAL | `watchEvents` + `completion` feature exist; the Flicks tab uses the shared ranking, not a Flicks-only model | Separate weights for `kind=motion` |

## 2. Search

| # | Capability | Status | Evidence | Next |
|---|---|---|---|---|
| S1 | People search, typo-tolerant (pg_trgm), relationship → verified → popularity ordering | VERIFIED | `routes_search2.py` `/search/v2`, app `Connect.tsx` | — |
| S2 | Hashtag search (`#tag` → posts carrying it) | VERIFIED | `/search/v2?type=posts&q=#tag` | — |
| S3 | Suggestions while typing + search history (delete) | VERIFIED | `/search/suggest`, `/me/search-history` | — |
| S4 | Hoods search | VERIFIED | search v2 Hoods type | — |
| S5 | Message search (Hush) | VERIFIED | `GET /search/messages` | — |
| S6 | Search in Indian languages / transliteration (e.g. "chai" ↔ "चाय") | MISSING | substring/trigram only | Add a transliteration index after the language packs land |
| S7 | Public web search page (SEO) | VERIFIED | `public_site.py` `/search` | — |

## 3. Tags, sounds, places

| # | Capability | Status | Evidence | Next |
|---|---|---|---|---|
| T1 | Hashtags on posts (admin can switch them off) | VERIFIED | `defaults.glow.hashtags`, `main.py` | — |
| T2 | Trending tags in Drift | PARTIAL | `Discover.tsx` counts tags **client-side from posts already loaded**, not server trending | `GET /tags/trending` (window + growth, like sounds) |
| T3 | Tag page (all posts for a tag, follow a tag) | PARTIAL | filter chip in Drift; no dedicated page or follow | Tag screen + follow |
| SN1 | Sound library + use a sound | VERIFIED | `routes_sounds.py` `/sounds`, `AudioStudio.tsx` | — |
| SN2 | Trending sounds (7-day use, growth-boosted) | PARTIAL | `GET /sounds/trending` exists; **the app doesn't call it** (AudioStudio uses `/sounds`) | Wire a "Trending" tab in AudioStudio |
| SN3 | Sound page (every Flick using a sound) | MISSING | no screen | Sound page |
| P1 | Place search, reverse geocode, map preview | VERIFIED | `routes_places.py`; smoke "places search" PASS | — |
| P2 | Nearby (opt-in, rounded km) | VERIFIED | `/places/nearby`, `Nearby.tsx` | — |
| P3 | Place page (all public posts at a place) | MISSING | — | Place screen |

## 4. People and onboarding

| # | Capability | Status | Evidence | Next |
|---|---|---|---|---|
| U1 | Interest quiz + "people to follow" at sign-up | PARTIAL | `routes_onboarding.py` (`/onboarding`, `/onboarding/quiz`, `/onboarding/suggestions`, `/me/interests`); **the app doesn't call these endpoints** | Wire into the onboarding flow (#49 screens) |
| U2 | Suggested people outside onboarding | MISSING | — | "People you may know" from friends-of-friends + contacts-free signals |
| U3 | Creator spotlight / awarded boosts | VERIFIED | admin BoostsDesk award (#101) | — |

## 5. Surfaces

| # | Capability | Status | Evidence | Next |
|---|---|---|---|---|
| D1 | Drift grid (Drops + Flicks + Hoods) | PARTIAL | `Discover.tsx` grids **posts already in the local feed cache**; there's no dedicated discovery endpoint | `GET /feed/v2?mode=discover` (exclude followed, diversity) |
| D2 | Flicks vertical feed | VERIFIED | Flicks tab; audio QA A2/A5 PASS (`REEL_AUDIO_ROOT_CAUSE.md`) | — |
| D3 | Share links + Open Graph previews | VERIFIED | `public_site.py` `/p/{id}`, `/@handle`, og tags | — |
| D4 | Challenges | VERIFIED (add-on) | `addons/routes_addons_b2.py`, `B2.tsx` | — |
| D5 | Hood discovery in Hush | VERIFIED | Hoods → Discover; empty/offline copy in #162 | — |

## Summary

- VERIFIED: 24 rows
- PARTIAL: 6 rows (R11, T2, T3, SN2, U1, D1)
- MISSING: 5 rows (R10, S6, SN3, P3, U2)

Cheapest wins, in order:
1. SN2: wire trending sounds in the app (the API already exists).
2. U1: wire onboarding interests and suggestions (the API already exists).
3. T2: server trending tags.
4. D1: a real discover feed mode.
