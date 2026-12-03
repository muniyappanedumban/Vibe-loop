# VibeLoop public website

Public marketing website for **VibeLoop** (crafted in Dharmapuri, Tamil Nadu). R111 (owner, 2 Dec 2026): the parent-company name is not used anywhere; `npm run build` fails if it appears in the build (scripts/check-brand.mjs), except the support email and the dendoadd.in domains.
Separate from the app repo (`../vibeloop`) and from the Admin app — nothing here links to or calls Admin.

Stack: Vite + React 19 + TypeScript + React Router 7. Every route is prerendered to static HTML at build time
(real content for crawlers and no-JS visitors) and hydrated in the browser.

```bash
npm install
npm run dev          # http://localhost:5288 (dev server)
npm run build        # type-check, client build, prerender 26 routes + 404, robots.txt, sitemap (if VITE_SITE_URL set)
npm run preview      # http://localhost:5289 — the production server (server/index.mjs): routing, headers, contact API
npm run test:server  # server integration tests (contact API, routing, caching, CSP)
node scripts/responsive-check.mjs   # every route at 11 widths (320–1920px)
npm test             # unit/component tests (vitest)
npm run e2e          # 16 end-to-end checks incl. axe WCAG 2.2 AA on every route, light + dark (needs preview running)
npm run screenshots -- --base http://localhost:5289 --label after   # 26 routes × mobile/tablet/desktop
npm run lint && npm run typecheck
```

Configuration is in `.env.example` (all values are public). With nothing set the site is fully browsable and
honest: login/signup and the contact form say clearly that they aren't connected, and crawling is blocked.

Where things live
- `src/content/features.ts` — every feature, its status (In testing / Partly built / Planned) and claims. Update when product status changes.
- `src/content/routes.json` — routes, titles, descriptions, indexability (used by app, prerender, sitemap, tests).
- `src/styles/tokens.css` — design tokens (colours from the app's own theme + icon gradient).
- `src/lib/api.ts` — typed client for `/auth/signup`, `/auth/login`, `/auth/mfa/verify`, `/auth/logout`, contact endpoint.
- `docs/REPORT.md` — implementation report, test results, blockers. `docs/DEPLOYMENT.md`, `docs/ANALYTICS.md`, `docs/CONTENT_SOURCES.md`.
- `evidence/` — baseline screenshots of what vibeloop.app serves today, final screenshots, manifests, e2e report.

Production: see docs/DEPLOYMENT.md (Dockerfile included). SEO/GEO: per-route meta + canonical, schema.org JSON-LD, sitemap with priorities, robots.txt allowing search and AI crawlers, llms.txt / llms-full.txt, 1200×630 share image, web manifest.
