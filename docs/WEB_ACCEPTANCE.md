# Web acceptance (user web app `/app/`)

Status: **Chrome, Firefox and WebKit (Safari engine) on the phone viewport, plus Chrome at 320 px: no real broken screens** (27 Nov update below). Real Safari on iPhone, real Android Chrome and the desktop viewport are NOT RUN. Edge is covered by the Chromium engine.
Source: the `/app/` crawl in PR #156 (`scripts/crawl-mobile.mjs`; full results in `docs/RELEASE_ACCEPTANCE_EVIDENCE.md` §4) plus the route-guard follow-up in #157.

## What was run

| Item | Value |
|---|---|
| Target | deployed staging `/app/` (Expo web export, `EXPO_BASE_URL=/app`), staging @ `84f0eaf` |
| Browser | Playwright `chromium.launch({ channel: 'chrome' })`, i.e. Google Chrome stable |
| Viewport | 390×844, `isMobile: true`, `hasTouch: true` (phone layout only) |
| Account | `@riya.makes` via the demo login code |
| Coverage | every registered screen plus one level of buttons on each |

## Results (Chrome)

| Check | Result |
|---|---|
| Screens opened | **137; 131 clean.** Hush 0 issues; Glow 6 flagged |
| Add-on screens reported as "unregistered" (RemixRelayChain, CreatorPollsOf, ComplimentShelf, BucketBoard, AccountRecovery) | NOTE: crawler false positive. They're registered at runtime (`ADDON_SCREENS`) or as top-level stack screens |
| PostDetail, BlinkChain, WatchParty, BlinkStickersEdit, Sparks opened with no route param | NOTE in #156, now **hardened in #157**: a friendly "couldn't find this … / Go back" state instead of a 404 or blank screen. A re-crawl of these 5 is pending after #157 deploys |
| ProductView CORS / ws errors | Only during the 84f0eaf restart; a re-crawl was clean → PASS |
| CORS | The API refuses foreign origins (a localhost preflight gets 400), which is correct |
| User-facing broken screen or button | **None found** |

## Known web-specific limits (from code, not yet browser-tested)

- Flick audio on web needs a first tap (browser autoplay policy). That's QA case A7 in `REEL_AUDIO_ROOT_CAUSE.md`: NOT RUN.
- Upload quality (#136): on web the picker hands over the original file; 720p/1080p resizing is iOS-only.
- Calls use the browser's WebRTC, untested on web.
- Push notifications aren't wired for web.

## Browser matrix

| Browser | Phone viewport | Desktop viewport | Status |
|---|---|---|---|
| Chrome (desktop engine, mobile emulation) | ✅ crawl PASS | not crawled | **Phone: PASS. Desktop: NOT RUN** |
| Chrome on Android (real device) | — | — | NOT RUN |
| Safari engine (Playwright WebKit) | ✅ crawl 129/137 clean, 0 real defects (27 Nov) | not crawled | **Phone: PASS (engine). Real Safari: NOT RUN** |
| Safari on iPhone | — | — | NOT RUN (needs a real device or the Simulator) |
| Firefox | ✅ crawl 130/137 clean, 0 real defects (27 Nov) | not crawled | **Phone: PASS. Desktop: NOT RUN** |
| Edge | — | — | Chromium engine, covered by the Chrome runs; not tested separately |
| Chrome at 320×844 | ✅ crawl 130/137 clean, 0 real defects (27 Nov) | — | PASS (errors/blank only; overflow not measured) |

Next step: re-run `scripts/crawl-mobile.mjs` with Playwright's `firefox` and `webkit` engines, plus a desktop viewport (1440×900), against the same staging build. Webkit is the closest stand-in for Safari until someone runs a real iPhone.


---

## Update 27 Nov 2026: Firefox, WebKit and 320 px (dendo-ea)

Run against the deployed `/app/`, using a local uncommitted variant of the crawler with `BROWSER`, `WIDTH` and `BASE` switches. Playwright 1.65.1 (Firefox 1572, WebKit 2388), 4 clicks per screen.

### Matrix

| Engine / viewport | Screens clean | Flagged | Real defects | Status |
|---|---|---|---|---|
| Chrome (Chromium), 390×844, mobile | 131 / 137 (27 Nov, 84f0eaf; [RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md)) | 6 | 0 | VERIFIED COMPLETE (crawl scope) |
| **Firefox**, 390×844 (touch, no mobile emulation) | 130 / 137 | 7 | 0 broken; 1 copy issue | VERIFIED COMPLETE (crawl scope) |
| **WebKit (Safari engine)**, 390×844, mobile | 129 / 137 | 8 | 0 broken; 1 copy issue | VERIFIED COMPLETE (crawl scope) |
| **Chrome, 320×844** (smallest phone width) | 130 / 137 | 7 | 0 broken; 1 copy issue | PARTIALLY COMPLETE: no errors, but layout overflow at 320 px isn't measured by the tool |
| Edge | — | — | — | Covered by the Chromium engine; not tested separately |
| Real Safari on iOS / Android Chrome on device | — | — | — | MISSING. Belongs to G3 (real device) |

## The flags (the same on all three new runs)

| Screen | What the crawler saw | Analysis | Verdict |
|---|---|---|---|
| Business, BusinessCampaignNew | `404 GET /business/account` "No business account — create one first" | The demo user has no business account. `Business.tsx` handles the 404 and shows the create-business form | Expected |
| BusinessCampaign | `/business/campaigns/undefined/report` | Opened with no campaign id (crawler artefact) | Artefact |
| BusinessBilling | 404 on `/business/billing` and `/business/invoices` | No business account. **The screen says "Billing settings arrive with the next server update"**, which is wrong: the real reason is "create a business account first" (`Business.tsx` ~L217/L235) | **Copy bug**, minor (vibeloop2) |
| BusinessLeads | 404 `/business/leads` | No business account | Expected (check the copy, as for Billing) |
| BoostDetail | `/boosts/undefined` | Opened with no boost id | Artefact |
| Channel BLANK | Channel screen with no id | Opened with no channel id; in the app it's only reached from a channel row | Artefact; hardening: show "Channel not found" |
| SnapView (WebKit only) | `GET /pulse cancelled` | A request aborted by the navigation, which WebKit reports as cancelled | Benign |
| "Unregistered navigation targets" | Add-on routes and AccountRecovery | Registered at runtime (`ADDON_SCREENS`) or as a top-level stack screen; the crawler reads App.tsx statically | Crawler false positive |

The earlier Chrome flags for PostDetail, BlinkChain, WatchParty and BlinkStickersEdit no longer appear, so those screens now guard missing params.
**No engine-specific failures:** the flagged set is the same in Firefox, WebKit and Chrome.

## Admin console

The admin console is a desktop web app at `admin-staging…/`, Chromium-built. The RBAC sweep (146 admin GET routes, 0 failures) is in RELEASE_ACCEPTANCE_EVIDENCE.md. Cross-browser crawling of the admin UI was **not** run: there's no admin crawler in the repo (`scripts/shoot-admin.mjs` takes screenshots only) — MISSING.

## Follow-ups

1. Business billing/leads copy when there's no business account (vibeloop2).
2. Detail screens opened without an id should say "not found" (Channel, BoostDetail, BusinessCampaign).
3. Add a horizontal-overflow check (`scrollWidth > clientWidth`) to the crawler for the 320 px pass.
4. An admin console crawler, or a Playwright smoke across Firefox and WebKit.
