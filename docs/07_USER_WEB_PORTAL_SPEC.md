# 07 · User web portal

Status as of 26 Nov 2026, develop @ c8b5174. What a member can do in a web browser today, from the real code.
Status words: VERIFIED / IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / UNKNOWN. Nothing below was run in a browser for
this doc, so nothing is marked VERIFIED.

## 1. Two public websites

There are two separate web fronts. Neither has a signed-in area.

| Site | Code | What it is |
|---|---|---|
| API-served site | `backend/app/public_site.py`, mounted under `/_site` (see `docs/SEO_GEO.md`) | Server-rendered HTML, no JavaScript. Marketing pages, CMS pages, public profiles and public Drops |
| Marketing site | `landing/` (Vite + React 19, prerendered; `landing/README.md`) | Product/marketing pages, legal pages, a login/signup form and a contact form. "Separate from the app repo and from the Admin app" |

## 2. What exists

| Capability | Where | Status |
|---|---|---|
| Landing, `/glow`, `/hush`, `/features`, `/safety`, `/about` | `public_site.py` routes (lines 135–184) | IMPLEMENTED_NOT_VERIFIED |
| Help, blog, legal pages from Admin → Pages (CMS) | `public_site.py` `/help/{slug}`, `/blog/{slug}`, `/legal/{slug}` | IMPLEMENTED_NOT_VERIFIED |
| Public profile `/@{handle}` | `public_site.py` `profile()` | IMPLEMENTED_NOT_VERIFIED. Shows name, handle, follower count, bio, up to 24 public Drops |
| Public Drop `/p/{pid}` | `public_site.py` `post()` | IMPLEMENTED_NOT_VERIFIED. Read-only: shows reaction and comment counts and says "Open in the VibeLoop app to react and comment" |
| Site search `/search` | `public_site.py` | IMPLEMENTED_NOT_VERIFIED. Only opted-in profiles and their public Drops; `noindex` (`docs/SEO_GEO.md`) |
| SEO plumbing: `robots.txt`, `sitemap.xml`, `llms.txt`, `manifest.webmanifest`, `og.png` | `public_site.py` lines 320–390 | IMPLEMENTED_NOT_VERIFIED. Staging is `noindex` everywhere (`docs/SEO_GEO.md`) |
| App links `/.well-known/assetlinks.json` | `public_site.py` | PARTIAL. Needs `ANDROID_SHA256` release fingerprint (`docs/SEO_GEO.md`) |
| Marketing routes (`/features/*`, `/products/*`, `/creators`, `/business`, `/advertisers`, `/privacy`, `/terms`, `/cookies`, `/contact`, `/login`, `/signup`, …) | `landing/src/content/routes.json`, `landing/src/pages/` | IMPLEMENTED_NOT_VERIFIED |
| Web login / signup | `landing/src/pages/Auth.tsx`, `landing/src/lib/api.ts` (`/auth/signup`, `/auth/login`, `/auth/mfa/verify`, `/auth/logout`) | PARTIAL by design. Login checks your details, then calls `/auth/logout` straight away: "This website has no signed-in area" (`Auth.tsx` lines 21, 49–50, 84) |
| Contact form | `landing/server/index.mjs` (per `landing/README.md`) | IMPLEMENTED_NOT_VERIFIED. Without config it says it is not connected (`landing/README.md`) |
| Privacy policy text (deletion grace period described) | `landing/src/pages/Legal.tsx` (`LEGAL_UPDATED = '26 November 2026'`) | IMPLEMENTED_NOT_VERIFIED |

## 3. Privacy rules for public pages

From `docs/SEO_GEO.md` (not repeated in full): a profile page exists only for verified, non-private, non-hidden,
non-suspended, non-teen accounts; indexing needs the member's opt-in (`PUT /me/seo`); teens can never opt in. Hush,
Moods, Blinks, follower lists and locations are never rendered. `public_site.py` `post()` filters on
`audience == "public"`, not hidden, already published.

## 4. Account and data actions

| Action | API | Client | Web status |
|---|---|---|---|
| Delete account (grace period, type @ID to confirm) | `POST /me/delete` (`backend/app/routes_trust.py` line 59); switch `privacy.selfDelete`, `privacy.deletionGraceDays` | `mobile/src/screens/Privacy.tsx` | MISSING on web. No web page calls it (grep of `landing/` and `public_site.py`) |
| Download my data | `GET /me/export` (`routes_trust.py` line 154); switch `privacy.selfExport`, rate-limited | `mobile/src/screens/Privacy.tsx` | MISSING on web |
| Hush export | `GET /me/hush-export` (`backend/app/routes_hush_settings.py` line 101) | UNKNOWN which client | MISSING on web |
| Public "how to delete your account" page (store listing requirement) | none found | — | UNKNOWN. Could exist as a CMS `/legal/{slug}` page; content lives in the DB, not the repo |

## 5. Expo app on the web

| Item | Evidence | Status |
|---|---|---|
| `react-native-web` dependency | `mobile/package.json` (`^0.21.4`) | Present |
| `web` script | `mobile/package.json`: `"web": "expo start --web"` (dev server only) | IMPLEMENTED_NOT_VERIFIED |
| `web` block in app config | `mobile/app.json`: only `favicon` | PARTIAL |
| Production `expo export --platform web` script or CI job | none found in `mobile/package.json` or `.github/workflows` | MISSING |
| Native-only modules (`react-native-webrtc`, `expo-secure-store`) working on web | `mobile/package.json` | UNKNOWN. Not checked; calls and secure storage likely need web fallbacks |
| Hush E2EE keys in a browser | see `docs/19_HUSH_ENCRYPTION_THREAT_MODEL.md` | UNKNOWN. No web key storage design found |

## 6. What a real logged-in web client still needs

All MISSING today:

1. A decision: ship the Expo app as web (`expo export`) or build a separate web client. Not recorded in
   `docs/31_DECISIONS_ASSUMPTIONS_BLOCKERS.md` as far as read for this doc (UNKNOWN).
2. Web session handling. The marketing site closes every session it opens (`Auth.tsx`); a web client needs a
   cookie or token strategy plus CSRF/CSP review (`docs/26_SECURITY_PRIVACY_COMPLIANCE.md`).
3. Signed-in web pages for delete account and data download, reusing `POST /me/delete` and `GET /me/export`.
4. Interaction on public Drops (react, comment, follow) — today read-only.
5. Hush on web: key storage and device linking (`docs/19_HUSH_ENCRYPTION_THREAT_MODEL.md`).
6. Hosting/CDN, domain and CI for the web build. Domain is unverified (see `landing/README.md`, `docs/30_DEPLOYMENT_ROLLBACK_PLAN.md`).

## 7. Unknowns

- Whether `expo start --web` currently compiles at all.
- Whether a public account-deletion help page exists in the CMS.
- Production domain for `/_site` vs `landing/`, and which one is canonical.
