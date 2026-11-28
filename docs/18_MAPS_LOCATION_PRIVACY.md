# 18 · Maps, location and privacy

Status as of 26 Nov 2026. Covers Places (#84, PR #55) and Orbit Map (#89). Requirement sources: v7 master command
§12, §17 (Orbit Map / Resonance Radius), §22.6 and §35.10.

## 1. What exists

| Capability | API | App | Admin control | Status |
|---|---|---|---|---|
| Place search for posts and Blinks | `GET /places/search` | `LocationPicker` (search, typed name) | `features.places`; Maps key in Plugs | IMPLEMENTED_NOT_VERIFIED on staging. Google results are BLOCKED_EXTERNAL (no Maps key yet); falls back to places already used on public posts |
| "Use my area" | `GET /places/reverse` | `LocationPicker` | `features.places` | IMPLEMENTED_NOT_VERIFIED |
| Map previews / location cards | `GET /places/preview` (server-proxied static map) | `MapPreview` | Maps key | BLOCKED_EXTERNAL (no key). Without a key, plain location cards are shown |
| Nearby (Resonance Radius) | `GET /places/nearby` | `Nearby` screen (1/3/5/10/25 km) | `features.places`, `limits.nearbyMaxKm` | IMPLEMENTED_NOT_VERIFIED |
| Orbit Map (friend location sharing) | `/orbit/*` | `Orbit` screen, `OrbitActivePill` | `features.orbit` (default OFF), `limits.orbitTtl1Min/2Min/3Min`, `limits.orbitMaxViewers` | IMPLEMENTED_NOT_VERIFIED; switched off until privacy/safety sign-off |
| Admin overview | `GET /admin/orbit/stats` | Admin → Maps & Location | `privacy.read` | IMPLEMENTED_NOT_VERIFIED |
| One-off location in a chat ("Place Drop") | chat message token | Hush chat attach | `features.placeDrop` | Existing. An explicit send by the user, exact by design |

## 2. Precision levels

| Level | Rounding | Used for |
|---|---|---|
| Area | 2 decimals (~1.1 km) | Your own position everywhere by default: reverse lookup, nearby search, Orbit "approximate", search bias sent to Google |
| Whole km | distance rounded to whole km, minimum 1 | Nearby results (coordinates of other people's posts are stripped) |
| Precise | 4 decimals (~11 m) | Orbit, only when the owner picks "precise" for that share |
| Exact public place | as returned by Google | A public place the user picks from search (a park, a café). This is not the user's own position |

The Maps API key never reaches the app. All Google calls go through `/places/*` on the server.

## 3. Orbit Map rules (enforced by the server)

- **Opt-in and owner-started.** There is no way to request someone's location.
- **Friends only.** Viewers must be current Hush friends (mutual by construction) and not blocked either way. A share
  ends automatically on unfriend or block.
- **Always time-limited.** Timer options come from admin limits (default 15 min / 1 h / 8 h, maximum 24 h). Expiry is
  enforced on the server at every read, so it does not depend on the app.
- **Ending.** The owner can stop one share or all shares. A viewer can hide a share sent to them. Stopping is allowed
  even when the feature is switched off.
- **Visible.** The owner sees "You're sharing your location" with a countdown per friend. `OrbitActivePill` shows it in
  module headers. Each viewer gets a notice when a share starts; the notice has no coordinates.
- **No history.** Only the last position is stored (`orbit_positions`, one row per owner), at the finest precision any
  active share allows. It is deleted as soon as no share is active. Share metadata (who, when, how it ended, but no
  coordinates) is kept 30 days, then deleted.
- **Updates.** The app sends the position while the Orbit screen is open, plus once when sharing starts. There is no
  background tracking. Viewers see "updated N min ago", and positions older than 15 min are labelled OLD.
- **Rate limits.** 20 share starts per hour per user (each start notifies friends). Location updates are accepted at
  most every 10 s.
- **Kill switch.** `features.orbit` (default **off**). When off: no new shares, no updates, and no positions served to
  anyone. Owners can still see and stop their shares.

## 4. Admin and advertisers

- Admin sees aggregate totals only (active shares, people sharing, ended by reason in 24 h, positions stored). There is
  no live map of members or staff, no pairs and no coordinates. The page needs `privacy.read`.
- Advertisers never receive individual location or location history. Ads must not use precise location (v7 §11).
- Location data is not sent to analytics.

## 5. Threats considered

| Threat | Mitigation |
|---|---|
| Stalking / coercion | Owner-started only; friends only; always expires; visible countdown; one-tap stop; viewers notified; no history |
| Account takeover | Sharing needs an active session plus the device's OS location permission. Shares expire within hours at most. Sessions and devices can be revoked (Security page) |
| Small-cohort inference | Nearby rounds your position and distances and lists posts, not people. Admin sees totals, not maps |
| Location spoofing | Values are validated for range only; there is no attestation (not claimed). The impact is limited to the sharer's own friends |
| Insider misuse | No admin endpoint returns positions or pairs. Database access is restricted to ops. The only stored position is the last one, deleted when sharing ends |
| Legal requests | The server can only produce the current position of someone actively sharing, plus 30 days of share metadata. There is no history to hand over |

## 6. Open items

- A Google Maps API key in Admin → Plugs → Maps (BLOCKED_EXTERNAL). Restrict it to the Places, Geocoding and Static
  Maps APIs and the staging API server's IP.
- Native in-app maps (react-native-maps) need an Android Maps SDK key in the app build. Not added; static previews are
  used instead.
- Per-market radius defaults and maximums: limits support per-country config layers, but only IN is configured.
- Privacy/legal sign-off before turning on `features.orbit` beyond staging.

## Advertising location (Vibe Reach spec §10, 28 Nov)
- **No map provider and no map key.** The Ads Manager uses a text selector: states/UTs from `/geo/states`, PIN lookup via
  `/geo/pin/{pin}` (district + state confirmed before adding), include/exclude lists (`web/src/extra.tsx` TargetingExtra +
  PlaceFinder). A drawn radius/polygon map is BLOCKED until a licence-free tile source is approved by the owner.
- **Hierarchy enforced** (ZoneLock, `ad_zones.py`, PR #309): country → state → PIN; exclusions always win.
- **Fail closed:** strict is the default for paid campaigns — a viewer whose location is unknown never sees a zone-locked ad.
- **Evidence label:** the location is the viewer's self-declared account state/PIN, not GPS; advertisers are told so.
- **Recheck at delivery:** the zone is checked when the slot is filled; the event token is short-lived.
- **Advertisers never see** exact locations or coordinates — only counts, folded below 100.
- **Hush:** owner decision 28 Nov allows Hush ad placements (default OFF); location for them is the same coarse, self-declared
  region — never message content, contacts or E2EE data.
