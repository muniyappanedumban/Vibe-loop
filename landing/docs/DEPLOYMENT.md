# Deploying the VibeLoop website

The site is a prerendered static build (`dist/`) served by a zero-dependency Node server (`server/index.mjs`)
that also provides the contact-form backend and an optional same-origin proxy for VibeLoop web log-in.

## Quick start (Docker)
```bash
docker build -t vibeloop-web \
  --build-arg VITE_SITE_URL=https://YOUR-DOMAIN \
  --build-arg VITE_DEPLOY_ENV=production .
docker run -d -p 8080:8080 -v vibeloop-web-data:/data \
  -e CONTACT_WEBHOOK_URL=https://hooks.example/... \
  vibeloop-web
```
Put it behind your load balancer / CDN with HTTPS. Health check: `GET /healthz`.

## Build-time variables (public — end up in the browser)
| Variable | Purpose |
|---|---|
| `VITE_SITE_URL` | Canonical origin, e.g. `https://vibeloop.in`. Enables canonical tags, `og:url`, breadcrumbs JSON-LD and `sitemap.xml`. |
| `VITE_DEPLOY_ENV` | `production` allows indexing (robots + meta). Anything else = `noindex` and `Disallow: /`. |
| `VITE_CONTACT_ENDPOINT` | Defaults to `/api/contact` in production builds (`.env.production`). |
| `VITE_API_BASE_URL` | Set to `/api/vibeloop` to enable web log-in/sign-up through the server proxy. |
| `VITE_ANNOUNCEMENT`, `VITE_ANNOUNCEMENT_HREF` | Optional dismissible announcement strip. |
| `VITE_ANALYTICS_ENDPOINT` | Optional consent-gated analytics collector. |

## Server variables
| Variable | Default | Purpose |
|---|---|---|
| `PORT` / `HOST` | `8080` / `0.0.0.0` | Listen address |
| `DATA_DIR` | `./data` (`/data` in Docker) | Contact messages are appended to `contact-messages.jsonl` (mode 600). Mount a volume. |
| `CONTACT_WEBHOOK_URL` | – | Optional: each message is also POSTed as JSON (`{text, record}`) — works with Slack/Discord/Google Chat-style webhooks or your own service. |
| `VIBELOOP_API_ORIGIN` | – | e.g. `https://api.vibeloop…` — enables `/api/vibeloop/auth/{login,signup,logout,mfa/verify}` proxy (no CORS changes needed). |
| `ALLOWED_ORIGINS` | – | Extra origins allowed to POST the contact form (same-origin is always allowed). |
| `TRUST_PROXY` | `1` in Docker | Use `X-Forwarded-For` for rate limiting behind a proxy. |

## What the server does
- Routing: `/path` → `dist/path/index.html`; `/path/` → 301 to `/path`; unknown → `404.html` with HTTP 404.
- Headers: CSP (inline theme script allowed by SHA-256 hash), HSTS, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, COOP.
- Caching: `/assets/*` immutable for a year; HTML revalidates; ETags + 304s; Brotli/gzip compression.
- Contact API: JSON only, same-origin, 16 KB limit, honeypot, 5 messages / 10 min / IP, server-side validation mirroring the form, stores a hashed IP only.

## SEO / GEO checklist after go-live
1. Submit `https://YOUR-DOMAIN/sitemap.xml` in Google Search Console and Bing Webmaster Tools.
2. Check `robots.txt` lists the sitemap and allows OAI-SearchBot/ChatGPT-User/PerplexityBot/ClaudeBot/Google-Extended.
3. Validate structured data with Google's Rich Results Test (Organization, FAQPage, MobileApplication, BreadcrumbList).
4. `llms.txt` and `llms-full.txt` are served at the root for AI assistants.
5. Share a page on WhatsApp/X to confirm the 1200×630 `og-image.png` preview.

## Rollback
Keep the previous image tag; redeploy it. Contact data lives in the `/data` volume and is unaffected.
