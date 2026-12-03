# VibeLoop public website — implementation report (2026-11-26)

Location: `~/Desktop/dendo/vibeloop-landing-website` (separate folder; the shared `vibeloop` repo was only read, never changed).
Not a git repo yet, not deployed anywhere.

## Verified facts vs assumptions
- Verified: brand = "VibeLoop by Dendo", crafted in Dharmapuri, Tamil Nadu (owner, 2026-11-26). App colours from `mobile/src/theme/tokens.ts`. Feature status from GAP_REGISTER + 2026-11-26 screen baseline (see CONTENT_SOURCES.md). Staging API `api-staging.vibeloop.dendoadd.in` is live (`/health` ok) with strict CORS.
- **Domain not verified.** `vibeloop.app` appears only as placeholder links in seed data, and today it serves a *different* site ("Vibeloop – Topic-first, vibe-driven content spaces", "VL" logo, Cloudflare/S3, last modified Feb 2026). Baseline screenshots: `evidence/baseline-vibeloop.app/`. So no canonical/sitemap is emitted and robots.txt blocks crawling until `VITE_SITE_URL` is set to a confirmed domain.
- Website logo: `public/vibeloop-mark.svg` is a website variant of the app icon recoloured to the app palette (violet + lime dot) at the owner's request. The app's own icon (pink/orange) is unchanged — decide whether the app icon should match.

## Routes (26 + 404), all prerendered
/, /features, /features/{glow,hush,blinks,loops,hoods,moods,vibe-studio,vault,echo,feed-dial,personas,wellbeing}, /creators, /business, /advertisers, /safety, /about, /help, /contact, /privacy, /terms, /cookies, /login, /signup (login/signup noindex).

## Integrations
| Thing | State |
|---|---|
| Login / signup | Real contract (`/auth/login`, `/auth/signup`, `/auth/mfa/verify`, `/auth/logout`). Off unless `VITE_API_BASE_URL` set → honest "not available" state. Verified against staging through the local proxy: wrong password → "Wrong email or password." No accounts were created. Session the site opens is closed immediately (site keeps no tokens). |
| Contact form | Posts JSON to `VITE_CONTACT_ENDPOINT`. **No endpoint exists** → validated form reports "Not sent" truthfully. |
| Analytics | None configured; consent-gated hook ready (docs/ANALYTICS.md). Site sets no cookies. |
| Announcement strip | Env-configured, dismissible, hidden when empty (hidden now). |
| Live data / status / app store links | None exist → not shown. |

## Test results (final build)
| Check | Result |
|---|---|
| Typecheck (tsc) | passed |
| Lint (oxlint) | passed, 0 warnings |
| Unit/component (vitest) | 45/45 passed |
| E2E journeys J1–J10, keyboard, broken links, no-JS, SEO, console errors | 16/16 passed (`evidence/e2e-report.json`) |
| axe WCAG 2.2 AA, all 26 routes × light + dark | 0 violations |
| Overflow / console errors in 78 screenshots (mobile 390, tablet 820, desktop 1440) | 0 |
| Performance (Playwright, home): mobile w/ 4× CPU + slow network | FCP/LCP ≈ 0.58 s, CLS 0, ~720 KB transferred |
| Performance desktop | FCP/LCP ≈ 0.18 s, CLS 0 |
| npm audit (prod deps) | 0 vulnerabilities |
| Screen-reader spot check (VoiceOver/NVDA) | **not run** (automated a11y only) |
| Lighthouse | **not run** (Playwright metrics above instead) |
| Staging deploy | **not run** — no authorisation |

## Screenshots
- `evidence/baseline-vibeloop.app/` — what the domain serves today (before).
- `evidence/v1-before-recolour/` — first version of this site (before the app-colour redesign).
- `evidence/after/` — final, 26 routes × 3 viewports, with `manifest.json` (route, viewport, timestamp, build id, HTTP status, overflow, console errors).

## Blockers / needs the owner
1. Confirm the public domain (vibeloop.app is serving someone else's or an old site).
2. Approved privacy policy and terms (pages say "being finalised").
3. A contact endpoint (or a verified support email for `VITE_SUPPORT_EMAIL`).
4. CORS: the site's origin must be added to the API's `CORS_ORIGINS` (infra session owns this) before web login/signup can be turned on.
5. Dendo legal entity name for the © line (currently "© Dendo").
6. Product conflict found: the app's Hush chat list says "1:1 chats sealed end-to-end when both sides have keys", but E2EE is PARTIAL and unreviewed. The website deliberately does not promise E2EE.
7. A promo slot exists on the Hush chat list (`PromoSlot placement="chat_list"`); the advertiser page states "no ads inside Hush conversations or calls, or Vault" — keep the app consistent with that rule.

## Update — v3 (2026-11-26, owner request)
- Removed all status labels ("In testing / Partly built / Planned"), "not yet" notes and pre-launch wording.
- Removed every screenshot containing demo/seed data; replaced with clean screenshots or purpose-built illustrations.
- Added: Dendo story, Nxa Ride section, all five published Dendo apps with verified Google Play / App Store links, future & innovation, organisation details (name and email only, per owner), full privacy policy, terms of service and cookie policy, contact details on Contact/Help/legal pages.
- Contact form now hands the message to the visitor's email app addressed to support@dendo.store when no form endpoint is set (it never claims to have sent anything).
- Checks after the update: typecheck + lint pass, 46/46 unit tests, 16/16 e2e incl. axe WCAG 2.2 AA (light + dark), 78 screenshots with no overflow/errors.

Still needed from the owner:
1. Founder name, role, photo and story (not in any file) — the /about founder section appears automatically once `FOUNDER` in src/content/company.ts is filled.
2. Legal review of the new privacy policy and terms (governing-law city, grievance officer name if required).
3. A Dendo company founding year/mission if you want them stated.
4. VibeLoop's own store links once it's published (the site does not claim it is on the stores).
5. Domain for the site (vibeloop.app serves an unrelated site).
