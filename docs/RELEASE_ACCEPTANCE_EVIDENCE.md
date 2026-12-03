# Release acceptance evidence — staging

Run on 27 Nov 2026 between 07:10 and 07:55 IST against **staging deployed at 84f0eaf** (vibeloop1 reported the queue drained at that sha).
Tooling is in the repo: `scripts/smoke_staging.py`, `scripts/validate_api.py` (this PR), and `scripts/crawl-mobile.mjs` pointed at the deployed `/app/`.
Raw JSON outputs are kept outside the repo. Status words: PASS / FAIL / NOTE.

## Summary

| Check | Result |
|---|---|
| End-to-end API journeys (`smoke_staging.py`) | **13 / 13 PASS** |
| Admin RBAC sweep (`validate_api.py`) | **146 admin GET routes, 0 failures**: anonymous and non-staff users get 401/403, and the owner never gets a 5xx. 16 routes with path params weren't swept |
| INR / IST / locale sweep (`validate_api.py`) | **14 endpoints, 0 failures**: every money object is INR with a ₹ display, every timestamp is epoch ms, and there's no $/USD |
| Web app `/app/` crawl, every screen plus one level of buttons | **137 screens; 131 clean**. Hush 0 issues; Glow 6 flagged, all analysed below. **No user-facing broken screen or button found** |
| Flick audio, QA A1 (earlier run, staging @ 9b249c4) | PASS. See RELIABILITY_AND_DISASTER_RECOVERY.md |
| GitHub Actions | **BLOCKED** (billing). The latest CI and deploy runs fail before starting; staging is deployed by the SSH fallback |

## 1. API journeys (smoke_staging.py)

| Journey | Result | ms | Detail |
|---|---|---|---|
| health | PASS | 221 | db=up redis=up |
| sign-in (user + staff) | PASS | 1353 | user @riya.makes · staff owner |
| feed | PASS | 230 | 10 posts |
| post + comment + react | PASS | 868 | post p_844221dcbded, comments=1 |
| chat send (1:1) | PASS | 668 | conv cv_u1 |
| upload + EXIF stripped | PASS | 387 | 373 B → 314 B, GPS removed |
| push token register/remove | PASS | 423 | added + removed |
| LifeReel | PASS | 237 | keys: period, from, to, generatedAt, you, glow |
| places search | PASS | 189 | 0 results |
| orbit status | PASS | 217 | shares=3 |
| admin vitals | PASS | 208 | keys: at, env, api, db, redis, realtime |
| ads slot (feed) | PASS | 423 | feed ad: yes · Hush: none |
| boosts quote | PASS | 181 | keys: enabled, canBuy, pricePerImpression, estimatedImpressions, maxMultiplier, minBudget |

Cleanup: the test post (with its comment and reaction), the chat message and the push token were deleted again. The 1 KB test photo stays because there's no media delete API.

## 2. INR / IST / locale sweep (validate_api.py, as the demo India user)

| Endpoint | Result |
|---|---|
| `/me/earnings` | PASS |
| `/money/plans` | PASS |
| `/store` | PASS |
| `/earn/gifts` | PASS |
| `/boosts/quote?budget=10000` | PASS |
| `/me/earnings/statement` | PASS |
| `/money/me` | PASS |
| `/feed?mode=fresh` | PASS |
| `/conv` | PASS |
| `/notices` | PASS |
| `/me/earnings/ledger` | PASS |
| `/status` | PASS |
| `/me/security-events` | PASS |
| `/me/sessions` | PASS |

## 3. Admin RBAC sweep (validate_api.py)

Every `GET /admin/*` route in the live `/openapi.json` without path parameters (146 routes) was called three ways: anonymous, as the demo creator, and as the owner.
**0 failures.** Re-run this after vibeloop3's remaining admin slices (`python3 scripts/validate_api.py`).
Not covered: role-by-role matrix checks, because staging has only an owner demo account and no moderator or finance demo accounts. Write routes were deliberately not exercised (read-only sweep).

## 4. Web app crawl (deployed `/app/`, signed in as @riya.makes via the demo login code)

137 screens opened, 131 clean. The flagged items:

| Flag | Analysis | Verdict |
|---|---|---|
| "Unregistered navigation targets": RemixRelayChain, CreatorPollsOf, ComplimentShelf, BucketBoard, AccountRecovery | The first four are add-on screens registered at runtime through `ADDON_SCREENS` (`extras/B10.tsx`, `B11.tsx` `SCREENS` maps). AccountRecovery is registered as a top-level `Stack.Screen` (PR #134). The crawler only reads static names in App.tsx | NOTE: crawler false positive, not a broken button |
| BlinkChain → `GET /chains/undefined` 404; BlinkStickersEdit → `/sparks/undefined/stickers` 404; WatchParty → `/conv/undefined/party` 404 | The crawler opens detail screens with no route params. In the app these are only reached from a Blink or chat that passes the id | NOTE: crawler artefact. Hardening idea: show "Not found" instead of calling with `undefined` |
| PostDetail → `GET /posts` 405 | Same cause: no `id` param | NOTE. Hardening: guard the missing id |
| Sparks BLANK | The Blink viewer opened with no stories or start index | NOTE: artefact |
| ProductView: CORS / ws errors in the first pass | Happened while staging restarted for the 84f0eaf deploy. **A re-crawl of ProductView was clean** | PASS on re-run |

CORS check: staging's API allows only its own origins. A localhost origin is refused (400 on preflight), which is correct. That's why the crawl ran against the deployed `/app/` instead of a local build.

## 5. APK

The newest signed staging APK on this Mac is `evidence/staging-apk/ci-906e924/VibeLoop-Staging-100/app-release.apk`, built from 906e924. It does **not** include the later work (account recovery, channels admin, shopping tags, backups, lock). A new APK for 84f0eaf has to be built by the APK path (vibeloop1's local signed-APK script while Actions is billing-blocked).

## 6. Open items

1. GitHub Actions billing: owner action.
2. Re-run the RBAC sweep after vibeloop3's admin slices.
3. Build and smoke-test the APK at 84f0eaf (vibeloop1).
4. Optional hardening: detail screens should guard missing route params (PostDetail, BlinkChain, WatchParty, BlinkStickersEdit, Sparks).
