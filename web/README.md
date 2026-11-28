# Glow Adworks — advertiser web portal (vlq #246)

Self-service web workspace for Glow advertisers. Pure client on the existing APIs — no new backend routes,
no second sign-in: it uses the shared VibeLoop identity (`/auth/login`, `/auth/mfa/verify`).

| Screen (hash route) | API |
|---|---|
| Sign in + 2-step | `POST /auth/login`, `POST /auth/mfa/verify` |
| Create business account `/` (no account) | `POST /business/account` |
| Dashboard `/` | `GET /business/account`, `GET /business/campaigns` |
| Campaigns `/campaigns`, detail `/campaigns/:id` | `GET /business/campaigns`, `GET /business/campaigns/:id/report`, `POST …/{submit,pause,resume,cancel}` |
| Wizard `/campaigns/new`, `/campaigns/:id/edit` | `POST /business/campaigns`, `PUT /business/campaigns/:id` |
| Creatives (on detail) | `GET/POST /business/campaigns/:id/creatives`, `POST /business/creatives/:id/submit`, `DELETE /business/creatives/:id`, `POST /media` |
| Leads `/leads` (+CSV) | `GET /business/leads` |
| Billing `/billing`, payment result `/billing/result` | `GET/PUT /business/billing`, `POST /business/wallet/topup` |
| Invoices `/invoices`, `/invoices/:id` (print/PDF) | `GET /business/invoices[/:id]` |
| Business `/profile`, Settings, Help | `GET /business/account`, `POST /auth/logout[-all]` |

Rules kept: Glow placements only (Hush never carries ads); wallet is credited only by the verified provider webhook — the
result page re-reads the server and never trusts the redirect; amounts are integer paise shown as INR; times in IST;
token in sessionStorage only; `noindex` + CSP whose `connect-src` is only the configured API origin; hash routes so the
server only ever serves the static shell. Test/sandbox payments only.

```
npm ci
VITE_API_URL=http://localhost:8787 npm run dev   # http://localhost:5180/ads/
npm run build                                     # dist/ (base /ads/)
```
Env: `VITE_API_URL`, `VITE_WEB_APP_URL` (account sign-up/recovery link, default `/app/`). The API must list the portal
origin in `CORS_ORIGINS`. Serving under `/ads/` (Caddy, CI build job) is vibeloop1's lane.

Later (endpoints from open PRs, wire when merged): #313 templates/audiences/creative library/versions/report.csv,
#278 price-book quote + receipts, #340 refund requests, #309 ZoneLock zones, #311 app-install objective, #292 org switcher.
