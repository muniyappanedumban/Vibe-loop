# Owner specs (verbatim)

| File | What |
|---|---|
| ENTERPRISE_MASTER_REQUIREMENTS.md | Master Enterprise Development & Admin Control Requirements (27 Nov 2026, 27 sections, 1,214 requirements) |
| HUSH_GLOW_MASTER_V2.md | Hush + Glow Master V2 (added by vibeloop1, #240) |
| FEED_SEARCH_INTERESTS.md | Interests, feed recommendation, search, stories, preferences and admin (17 sections; audit rows by vibeloop3) |
| other files | earlier owner master prompts, as received |

Trace of the enterprise spec against the code: `docs/registers/ENTERPRISE_MASTER_TRACE.csv`
(one row per requirement: status EXISTING / PARTIAL / MISSING / NEEDS_DECISION / OWNER, the current name in the app, evidence path:line, gap, size).
Single-pass audit of develop on 27 Nov 2026 by read-only agents; rows are not yet independently verified — confirm the evidence before building.

## One checklist: `docs/registers/REQUIREMENT_TRACEABILITY.csv` (vlq #193)
1,742 rows, original ids kept, no second matrix: enterprise spec trace (EM-*), MASTER_GAP_REGISTER (its ids),
200 PRD features (PRD-nnn, from mobile/src/data/prd.ts), 150 social-roadmap features (SOC-nnn, features.ts; SAME-AS-PRD links),
add-on screens (ADDON-<route>). "IMPLEMENTED-UI" = a registered screen exists; it does not prove a backend or admin control.
Regenerate when a source changes; the Hush+Glow V2 rows live in docs/HUSH_GLOW_V2_GAP.md and link by HGV2 id.
