# Analytics event map

Off by default. Events are sent only if `VITE_ANALYTICS_ENDPOINT` is set **and** the visitor chose "Allow analytics" on /cookies
(stored in localStorage `vl-analytics-consent`). Transport: `navigator.sendBeacon` (fallback `fetch`, no credentials).

| Event | Fields | When |
|---|---|---|
| `page_view` | `path` | Every route change |
| `cta_click` | `id`, `path` | Any CTA button/link (ids like `hero_get_started`, `header_login`, `creators_signup`) |
| `form_result` | `form` (contact/signup/login), `outcome` (success/error/not_configured/invalid) | Form submit |

Every event also carries `ts`. Never sent: names, emails, @IDs, message text, passwords, tokens, location, query strings.
Retention: set by whichever collector is configured (none today) — document it here when one is chosen.
