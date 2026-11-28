# INDIA_ZONE_REGISTER — India-only admin spec §03 (vibeloop4, vlq #315, 28 Nov 2026)

Status against develop + open PRs. VERIFIED = code + test; IN PR; PARTIAL; MISSING. This branch = `task/315-notify-vibeloop4`.

| # | Requirement | Status | Where / test |
|---|---|---|---|
| 1 | 28 states + 8 UTs | VERIFIED | `geo_india.STATES` (36, GST codes); `test_geo_india.py` |
| 2 | state → district → city → locality/ward → zone | PARTIAL · IN PR #349 | #349 zone levels region/zone/city/town/local_area with parents; city/ward master tables not built (needs an official dataset) |
| 3 | PIN as an overlapping attribute | PARTIAL · IN PR #349/#309 | one PIN → one district today; multi-district PINs wait for the official PIN dataset |
| 4 | Polygon zones | VERIFIED (this branch) | `zone_shapes.py` (point-in-polygon, India bounds, area > 0); `test_zone_shapes.py` |
| 5 | Radius zones | VERIFIED (this branch) | `zone_shapes.py` (haversine, 0.2–200 km) |
| 6 | Overlap warnings | VERIFIED (this branch) | `overlaps()` reported on every save + admin page, with the winner by priority |
| 7 | Zone priority | VERIFIED (this branch) for map zones · IN PR #349 "most specific wins" for named zones | `priority` 0–100 |
| 8 | Versioned datasets + rollback | VERIFIED (this branch) for map zones | every save = new version; `/admin/zone-shapes/versions`, `/rollback/{v}`; geo CSV import (`/admin/geo/import`) still unversioned → PARTIAL |
| 9 | Strict geo fails closed | VERIFIED for map zones (no zone / no location / outside India → `[]`) · IN PR #309 for paid campaigns | `zones_at()`; stale/denied device location: callers pass no location → not eligible |
| 10 | No exact coordinates to advertisers/staff | VERIFIED by design | zone lookups return keys only; coordinates are never stored per person; #309 reach estimates rounded |
| 11 | Estimates labelled not guaranteed | IN PR #309 | rough, rounded reach |
| 12 | Admin zone UI (create/edit/preview) | VERIFIED (this branch) for map zones | admin page *Map Zones* (`ZoneShapes.tsx`): add/edit/delete, overlaps, preview a point, versions + restore; named zones JSON in `/admin/zones` |
| 13 | Manual home region | IN PR #349 | `/me/region` |

Blockers: official city/ward and PIN↔district datasets (owner to supply; no invented data).
