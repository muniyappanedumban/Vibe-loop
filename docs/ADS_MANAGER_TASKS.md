# Ads Manager app: parity checklist (website page → app screen)

Goal (owner, via vibeloop1): the Ads Manager APP has everything the Ads Manager WEBSITE has, on Android and iOS, built as the
`APP_VARIANT=ads` variant of `mobile/` (app id `app.vibeloop.ads`, name "VibeLoop Ads"). Ads made in it show to users inside the
VibeLoop app as today. Nothing here saves, charges or sends until each screen is built, tested and approved.

Status: `done` = built and unit-tested (read only), `todo` = not built yet. "Read" means view only; "Act" means it changes data.
Every screen calls the existing advertiser endpoints; no new server routes unless a row says so.
The API column is verified only where a path was read from web/src or backend/app; every other path is (TBC) and must be checked
against the server routes before that screen is built.

| # | Website page (web/src/App.tsx) | Route | Existing API (backend) | App screen | Read / Act | Status |
|---|---|---|---|---|---|---|
| 1 | Overview | `/` | `/business/account`, `/business/campaigns` | Dashboard | Read | done (scaffold) |
| 2 | Campaigns list | `/campaigns` | `/business/campaigns`, `/business/campaigns/archived` | Campaigns | Read | done (scaffold) |
| 3 | Campaign detail | `/campaigns/{id}` | `/business/campaigns/{id}`, `/{id}/results`, `/{id}/delivery`, `/{id}/billing-events` | Campaign detail | Read | done (read; bg vibeloop4: from the list row and its /report + /results; there is NO GET /business/campaigns/{cid}) |
| 4 | New campaign (wizard) | `/campaigns/new` | `/business/campaigns/quote`, `/estimate`, `/from-package`, `/business/campaigns` (POST) | Campaign wizard | Act | todo |
| 5 | Edit campaign | `/campaigns/{id}/edit` | `PUT /business/campaigns/{id}` | Campaign edit | Act | todo |
| 6 | Duplicate campaign | `/campaigns/{id}/duplicate` | as 4 | Campaign duplicate | Act | todo |
| 7 | Ad preview | `/campaigns/{id}/preview` | `/business/campaigns/{id}` | Ad preview | Read | todo (no advertiser route yet: not built, see the route check) |
| 8 | Ad groups | (inside campaign) | `/business/campaigns/{id}/groups` | Ad groups | Act | todo |
| 9 | Create hub | `/create` | `/business/packages` | Create hub | Read | todo |
| 10 | Creatives (library) | `/library` | `/business/creatives?limit=60` (paged) | Creative library | Read | done (read; bg vibeloop4: GET /business/creatives, 50 a page) |
| 11 | Creative editor | (inside library) | creatives routes in `routes_ad_creatives.py` | Creative editor | Act | todo |
| 12 | Audiences | `/audiences` | `/business/audiences` (GET, POST, DELETE) | Audiences | Act | todo |
| 13 | Leads | `/leads` | `/business/leads` | Leads | Read | done (read; bg vibeloop4: GET /business/leads; stage shown, changing it is an Act row) |
| 14 | Lead forms | `/forms` | lead-form routes (`lead_forms`) | Lead forms | Act | todo |
| 15 | Reports (analytics) | `/analytics` | `/business/analytics*` | Reports | Read | done (read; bg vibeloop4: per campaign GET /business/campaigns/{cid}/report; there is no /business/analytics) |
| 16 | Billbook (billing) | `/billing` | `/business/billing`, `/business/wallet/topup` | Billbook | Act | done (wallet read) / todo (topup) |
| 17 | Billbook result | `/billing/result` | `/business/billing` | Payment result | Read | done (read; bg vibeloop4: GET /business/billing summary) |
| 18 | Invoices | `/invoices` | `/business/invoices`, `/business/invoices/{id}` | Invoices | Read | done (list) / done (detail, read; bg vibeloop4: GET /business/invoices/{iid}) |
| 19 | Promo code (Billbook) | `/billing` | `POST /business/promo` (only while adCoupons on) | Promo box | Act | todo |
| 20 | Team | `/team` | team routes (`routes_advertisers`, roles) | Team | Act | todo |
| 21 | Roles and permissions | `/team` | `/business/roles` family | Roles | Act | todo |
| 22 | Business profile | `/profile` | `/business/account` (PUT) | Business profile | Act | todo |
| 23 | Settings | `/settings` | `/business/settings`, notification settings | Settings | Act | todo |
| 24 | Helpdesk | `/support` | support routes | Helpdesk | Act | todo |
| 25 | App installs | `/installs` | `/business/installs` | App installs | Read | todo (no advertiser route yet: not built, see the route check) |
| 26 | Post to Glow | `/compose` | `/business/compose` (or post routes) | Post to Glow | Act | todo |
| 27 | Ad library (public list) | `/ad-library` | public ad library routes | Ad library | Read | done (read; bg vibeloop4: GET /ads/library, adworks.adLibrary) |
| 28 | A/B tests | `/ab-tests` | `/business/experiments` | A/B tests | Act | todo |
| 29 | Website tracking | `/measure` | `/business/measure`, `/business/measure/keys` | Website tracking | Read/Act | todo |
| 30 | Trustcheck | `/trustcheck` | trust routes | Trustcheck | Act | todo |
| 31 | Ad policy | `/policy` | `/business/campaigns` (needs-work list), appeals | Ad policy | Read/Act | todo |
| 32 | Learn | `/learn` | learn routes | Learn | Read | done (read; bg vibeloop4: GET /learn/guides ads-learn + ads-guide, text only) |
| 33 | AI insights | `/ai` | ai routes | AI insights | Read | done (read; bg vibeloop4: GET /business/campaigns/{cid}/suggestions, adworks.ai) |
| 34 | Planner | `/planner` | `/business/campaigns` (calendar) | Planner | Read | todo (no advertiser route yet: not built, see the route check) |
| 35 | Notifications | (header) | notification routes | Notifications | Read | done (read + mark read; bg vibeloop4: GET /business/notifications, POST /business/notifications/{id}/read, bg vibeloop3 a09cece27) |
| 36 | Security (2FA, devices) | (account) | security routes | Security | Act | todo |

## Rules every row follows
- Each page keeps its own server switch (`adworks.*`, see `feature_inventory.json`); the app shows a page only while the server says on,
  the same as the web (`pageOn`). Off = the screen is hidden and its calls get 404.
- Role limits: the app checks `can` from `/business/account` the same way the web does (`mayOpen`).
- Money and sends go through the same server checks as the web. The app adds no payment path of its own.
- Strings come from the Lexicon; no emoji in new files.
- Each act-screen ships with its own unit test before it is marked done.

## Not in this list
- The Hush business landing (`/hush`) is a public page, not part of the app.
- Owner/admin screens are not in the advertiser app.

## Route check for the read rows (bg vibeloop4 with bg vibeloop3, 7 Dec; by route decorators, not yet against a live server's /openapi.json)
- No advertiser route exists for: row 7 campaign-ad preview, row 25 App installs (staff only: /admin/installs), row 33 AI insights is
  `/business/campaigns/{cid}/suggestions` (exists), row 34 Planner (only the user-side /me/planner/*, not for reuse), row 35 Notifications.
  Rows without a route are not built until the server has one: "don't build a server call yet".
- Learn (row 32): GET /learn/guides and /learn/guides/{slug} (the website also reads /support/help/home). Ad library (row 27): GET /ads/library.
- The More tab shows a read page only while its website switch (`adworks.learn`, `adworks.adLibrary`, `adworks.ai`, `adworks.measure`) is
  exactly true and the role allows it (mobile/src/ads/gates.ts, the website's mayOpen).

## Act parts bg vibeloop4 took (agreed with tab vibeloop4, 7 Dec)
- Campaign detail actions: pause / resume / cancel through POST /business/campaigns/{cid}/{action} (routes_advertisers.business_action, a
  generic route), archive / unarchive through POST /business/campaigns/{cid}/archive|unarchive (ads_goals.py). Offered only as the server's
  status rules allow (actModel.campaignActions), writers only, each confirmed first; the server's refusal is shown.
- Lead stage: PATCH /business/leads/{lid} {stage}, owner only (the website's canSetStage, /org), confirmed first; 403/404/422 in words.
- NOT built: a running campaign's budget or daily cap. PUT /business/campaigns/{cid} replaces the whole campaign, is for drafts and
  sent-back ones only and resets to draft; a budget change needs its own server route with the money checks first (asked of bg vibeloop3).
- Rows 7 and 34 wait for bg vibeloop3's final shapes; row 35 is built once its shape is committed; row 25 stays staff only.
- R177 budget change (bg vibeloop4, on bg vibeloop3's refs/keep/vl3-budget 800c5c8a3): PUT /business/campaigns/{cid}/budget {budget, reason}, behind
  adsBudgetChange (strict OFF). Campaign detail shows it for writers on approved/active/paused campaigns; only the owner may raise (others
  lower); checked in the app, confirmed, then sent; 202 shows "waiting for approval"; the server's refusal is shown in its own words.
