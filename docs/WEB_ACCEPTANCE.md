# Web acceptance (user web app `/app/`)

Status: **Chrome only (mobile viewport)**. Safari, Firefox and Edge are NOT RUN.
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
| Safari (macOS) | — | — | NOT RUN |
| Safari on iPhone | — | — | NOT RUN (needs a real device or the Simulator) |
| Firefox | — | — | NOT RUN |
| Edge | — | — | NOT RUN |

Next step: re-run `scripts/crawl-mobile.mjs` with Playwright's `firefox` and `webkit` engines, plus a desktop viewport (1440×900), against the same staging build. Webkit is the closest stand-in for Safari until someone runs a real iPhone.
