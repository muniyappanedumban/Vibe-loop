# SEO, GEO and AI-search plan (public website)

The public website is server-rendered HTML with no JavaScript. It is served by the API under `/_site` (`backend/app/public_site.py`).

## What is in place
| Area | What we ship |
|---|---|
| Pages | `/` (landing + FAQ), `/glow`, `/hush`, `/features`, `/safety`, `/about` (Dendo, Dharmapuri), `/help` + `/help/{slug}`, `/blog` + `/blog/{slug}`, `/legal/{slug}`. Help, blog and legal pages come from Admin → Pages (CMS). |
| Member pages | `/@handle` public profiles and `/p/{id}` public Drops. See the privacy rules below. |
| Technical SEO | Canonical URLs, `hreflang` en-IN, meta descriptions, Open Graph and Twitter cards (1200×630 `og.png`), `manifest.webmanifest`, `sitemap.xml` (static pages, CMS pages, opted-in profiles and their public Drops, `lastmod`), `robots.txt`, `X-Robots-Tag`, 404 pages that are `noindex`, cache headers, gzip (API middleware). |
| Structured data (JSON-LD) | `Organization` (Dendo, Dharmapuri, Tamil Nadu, IN), `WebSite` + `SearchAction` (sitelinks search box), `SoftwareApplication` (Android, free, INR), `FAQPage` (landing and CMS FAQ pages), `ItemList` (features), `Article`/`WebPage` (CMS), `ProfilePage` + `Person`, `SocialMediaPosting` with interaction counts. |
| GEO / AI answer engines | `/llms.txt` gives a factual summary, features, facts and key pages. The landing FAQ is written as short, quotable facts (who, what, where, price, platforms, privacy). The "Last updated" dates are real. AI **search** crawlers are always allowed when the site is indexable: OAI-SearchBot and ChatGPT-User (ChatGPT search), PerplexityBot, Bingbot (which also powers Copilot and ChatGPT web results), Googlebot and Applebot. AI **training** crawlers (GPTBot, Google-Extended, CCBot, ClaudeBot, Bytespider, Applebot-Extended, meta-externalagent) are blocked by default; set `AI_TRAINING=allow` to let them in. |
| Performance | No JS, inline critical CSS, system fonts, lazy images with width/height, one round trip, `stale-while-revalidate`. |
| Mobile | Responsive layout from 320 px up (grid auto-fill, sticky header only on wide screens, full-width search on phones), `viewport-fit=cover`. Reduced-motion users get no hover motion. |
| App links | `/.well-known/assetlinks.json` (needs `ANDROID_SHA256` = release key fingerprint) so `/@handle` and `/p/{id}` links open in the app. |

## Privacy rules
- A profile page exists only for verified accounts that are not private, hidden, suspended or teen.
- A profile is **indexable** (sitemap, `index,follow`) only when the member opts in: `PUT /me/seo {indexProfile:true}`, which Studio adds as a toggle in Privacy. Teens can never opt in.
- A Drop page exists only for public, visible, published Drops of such accounts, and follows the same index rule.
- Never rendered: Hush, Moods, Blinks, follower lists, locations or coordinates, private fields.
- Site search only lists opted-in profiles and their public Drops, and is itself `noindex`.

## Staging vs production
- Staging leaves `SITE_INDEX` unset. Everything is `noindex`, `robots.txt` disallows everything, and you can review it at `https://api-staging.vibeloop.dendoadd.in/_site/`.
- Production: set `SITE_URL=https://<public domain>`, `SITE_INDEX=1` and `PLAY_URL=<Play Store link>`. Optionally set `ANDROID_SHA256` and `AI_TRAINING`. Then add a site block to the Caddyfile:
  ```
  {$WEB_HOST} {
      rewrite * /_site{uri}
      reverse_proxy api:8000
  }
  ```
  You also need a DNS record for the host (owner action).
- After launch: submit `sitemap.xml` in Google Search Console and Bing Webmaster Tools. Bing also feeds ChatGPT search and Copilot. Use IndexNow on publish (future work).

## Not done yet (owner or product decisions)
- The public domain and DNS record, Search Console and Bing verification, and the Play Store URL.
- Localised pages (Tamil, Hindi) with `hreflang` alternates. The strings live in the CMS, so adding them means adding CMS pages per language.
- Rich previews for video Drops (`VideoObject` with thumbnails). This needs poster frames from the render worker exposed publicly.
