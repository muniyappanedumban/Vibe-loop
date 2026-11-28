# 08 · Advertiser portal (Adworks)

Status as of 26 Nov 2026, develop @ c8b5174. The advertiser experience as the code has it. Status words:
VERIFIED / IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / UNKNOWN. How ads sit next to organic content, Boosts and
the auction maths is in `docs/15_ADS_AND_SPARK_BOOST_INTERACTION.md`; ledger postings in
`docs/16_LEDGER_SPINE_ACCOUNTING.md`; commissions in `docs/17_COMMISSION_ENGINE.md`. Not repeated here.

**Headline (updated 28 Nov):** the advertiser web portal now exists — `web/` (Glow Adworks, PR #409 + #481 + Vibe Reach §05 nav). Earlier note: the advertiser **API** was broad with **no advertiser UI**. No file in `mobile/`,
`admin/src/` or `landing/src/` calls `/business/*` (grep), there is no `AdsManager*` page in `admin/src/pages/`, and
no `Business` screen in `mobile/src/screens/`, although campaign review notices point to `route="Business"`
(`routes_advertisers.py` `review()`).

## 1. Code

| File | Role |
|---|---|
| `backend/app/routes_advertisers.py` | Adworks: business account, wallet, campaigns, delivery events, review, ad preferences. Mounts the two routers below. Included in `backend/app/main.py` line 677 |
| `backend/app/routes_ad_creatives.py` | ADS-2 formats, creative review, brand safety, leads |
| `backend/app/routes_ad_billing.py` | ADS-4 billing settings, recharge, invoices, credit lines, GST |
| `backend/app/ads_auction.py` | ADS-1 auction (CPM/CPC/CPV, quality score, second price, sealed price token) |
| `backend/app/models_ads.py` | `Advertiser`, `AdWalletEntry`, `Campaign`, `AdEvent` |
| `backend/app/routes_ads.py` | `GET /ads/slot` and admin house Boosts (`/admin/ads`, `/admin/ads/slabs`) |
| `routes_ad_measure.py` (ADS-3) | Named in doc 15, but **not present** in `backend/app/` at this sha. UNKNOWN whether renamed or not merged |

## 2. Endpoints (from `@router` lines)

**Advertiser (any signed-in adult, `current_user`):**

| Area | Endpoints |
|---|---|
| Account | `POST /business/account`, `GET /business/account` |
| Wallet | `POST /business/wallet/topup` |
| Campaigns | `POST /business/campaigns`, `PUT /business/campaigns/{cid}`, `POST /business/campaigns/{cid}/{submit\|pause\|resume\|cancel}`, `GET /business/campaigns`, `GET /business/campaigns/{cid}/report` |
| Bids | `PUT /business/campaigns/{cid}/bid`, `GET /business/campaigns/{cid}/bid` |
| Creatives | `POST /business/campaigns/{cid}/creatives`, `GET /business/campaigns/{cid}/creatives`, `PUT /business/creatives/{crid}`, `POST /business/creatives/{crid}/submit`, `DELETE /business/creatives/{crid}` |
| Leads | `GET /business/leads` |
| Billing | `GET/PUT /business/billing`, `POST /business/billing/recharge`, `GET /business/invoices`, `GET /business/invoices/{iid}` |

**Viewer side:** `GET /ads/slot`, `POST /ads/campaigns/{cid}/event`, `POST /ads/creatives/{crid}/lead`,
`POST /ads/creatives/{crid}/chat`, `GET/PUT /me/ad-preferences`.

**Staff:** moderation (`perm("moderation")`): `POST /admin/campaigns/{cid}/review`, `GET /admin/ads/creatives`,
`POST /admin/ads/creatives/{crid}/review`, `GET/PUT /admin/ads/brand-safety`. Finance (`perm("finance")`):
`PUT /admin/advertisers/{aid}/credit`, `POST /admin/ads/invoices/run`, `GET /admin/ads/invoices[/{iid}]`,
`GET/PUT /admin/gst/settings`, `GET /admin/gst/report[.csv]`, plus in `routes_advertisers.py` `GET/PUT /admin/ads/policy`,
`GET /admin/advertisers`, `POST /admin/advertisers/{aid}/verify`, `POST /admin/campaigns/{cid}/refund`,
`GET /admin/advertisers/{aid}/invoice`. Moderation also owns `GET /admin/campaigns`, `GET /admin/campaigns/{cid}/report`
and `GET /admin/ads/auction/preview` (`routes_advertisers.py` lines 364–480).

## 3. End-to-end flow (module docstring, `routes_advertisers.py`)

| Step | What happens | Status |
|---|---|---|
| 1. Sign up | `POST /business/account`. Teens get 403 "Business accounts are for adults" (line 101) | IMPLEMENTED_NOT_VERIFIED |
| 2. Verify | Staff `POST /admin/advertisers/{aid}/verify`; submit requires verified when policy `requireVerified` | IMPLEMENTED_NOT_VERIFIED |
| 3. Fund | Prepaid wallet top-up via provider payment link, webhook credits wallet; `/business/billing/recharge` gives a sandbox link on staging (`routes_ad_billing.py` docstring). Agencies can get a post-paid credit line | IMPLEMENTED_NOT_VERIFIED; live payments UNKNOWN |
| 4. Build | Campaign draft (name, type, objective, post, pricing, budget, daily cap, window, targeting, placements); creatives in formats `image`, `video`, `carousel`, `blink`, `flick`, `click_to_chat`, `lead_form` | IMPLEMENTED_NOT_VERIFIED |
| 5. Submit | Needs spendable ≥ budget (fixed) or min(budget, daily cap); else 402 "Add at least ₹… to your ad wallet first" | IMPLEMENTED_NOT_VERIFIED |
| 6. Review | Automatic brand-safety check ("block" stops submission, "review" flags the reviewer), then staff approve / reject / request changes (note required for reject/changes). CPM rate locked at approval. Editing an approved creative sends it back to draft | IMPLEMENTED_NOT_VERIFIED |
| 7. Deliver | Auction picks a winner for `GET /ads/slot`; second price sealed in a signed token; event endpoint charges that price | IMPLEMENTED_NOT_VERIFIED |
| 8. Measure | `GET /business/campaigns/{cid}/report`: "Impressions count once per viewer per hour; clicks once per viewer per day. No other conversions are measured." (line 224). Leads listed in `/business/leads` | PARTIAL. No conversion tracking; ADS-3 file absent |
| 9. Invoice | Monthly tax invoices / credit notes, idempotent per advertiser + month; spend recognised GST-inclusive, invoice moves GST to `tax_payable` (`routes_ad_billing.py` docstring). GSTIN + place of supply on `/business/billing` | IMPLEMENTED_NOT_VERIFIED |

## 4. Rules enforced on the server

- **No ads in Hush, calls or Vault.** Placements are feed, explore, flicks, blinks only (`ads_auction.py` docstring;
  `routes_ad_creatives.py` docstring); `place=chat_list` returns null (doc 15 §1).
- **Teens:** cannot open business accounts; personalized ads always off (`ads_auction.py` `personalized()`;
  `PUT /me/ad-preferences` rejects `personalized` for teens, lines 504–512); never see adults-only or restricted-category
  campaigns, and accounts without a birth date are treated the same for those (lines 238–239); never see lead forms.
- **Targeting** is country, user-chosen interests, adults-only. Never messages, moods, health or sensitive data.
  Interest-targeted campaigns skip anyone not personalized (line 243).
- **Labelling:** every sponsored item is labelled "Sponsored"; click-to-chat DMs are labelled.
- **Leads:** encrypted at rest, kept 90 days, one submission per person per form.
- **Frequency/pacing:** daily and session caps and min spacing from KV `ads/policy`; spacing is client-placed only
  (doc 15 §6).

## 5. Gaps

| Gap | Status |
|---|---|
| Ads Manager UI for advertisers (web or app) | MISSING. API only |
| Admin UI for advertiser verification, campaign review, creative review, brand safety, ad invoices, GST | MISSING. `admin/src/App.tsx` only calls `/admin/ads` and `/admin/ads/slabs` (house Boosts page `boosts`, line ~1661) |
| Advertiser sign-in on the web | MISSING. `landing/` has `/advertisers` and `/business` marketing pages only and no session (see `docs/07_USER_WEB_PORTAL_SPEC.md`) |
| Conversion measurement, brand lift, A/B tests (ADS-3) | MISSING / UNKNOWN (file absent) |
| Live payment provider for wallet top-up | UNKNOWN |
| Spark Boost (one-tap boost own Blink) | MISSING (doc 15 §6) |
| Tests and staging proof for any step above | UNKNOWN; see `docs/28_TEST_STRATEGY_AND_RESULTS.md` |


## Web portal (Vibe Reach spec §05/§06, 28 Nov 2026)
Served at `/ads/` (Caddy, #411). Sign-in = shared VibeLoop identity (+2FA). Hush landing (`#/hush`): business tools; Hush ad
placements follow the owner's 28 Nov decision (admin switches, default OFF). Nav: Overview · Campaigns · Create · Creatives · Audiences · Leads · Reports · Billing · Team ·
Settings · Support; More: Lead forms · App installs · Post to Glow · Invoices · Business profile.

| Screen | Status | Source |
|---|---|---|
| Sign-in, onboarding, business profile, verification state | VERIFIED (E2E) | #409 |
| Account switch, team/org | IN PR | #481 |
| Create hub (ad / organic post / installs / lead form) | IN PR | this PR |
| Wizard Quick + Advanced, templates, saved audiences, estimate, duplicate, price-difference confirm on edits | IN PR | #409, this PR (#313 endpoints) |
| Targeting: countries, interests, 18+, placements (Glow + Hush groups, disabled unless admin policy allows), langs, cities, app version, hours, ZoneLock text selector + PIN lookup | IN PR | #409, #481, this PR |
| Preview (feed / Flick / Blink) | IN PR | #481 |
| Campaign detail: live controls, moderation status/resubmit, stats, by-day CSV, full report CSV, history | VERIFIED (E2E) / IN PR | #409 (#290/#313) |
| Creatives library + copy | IN PR | #409 (#313) |
| Audiences page | IN PR | this PR (#313) |
| Leads (ad lead forms) + OneForm lead forms: builder, web link, inbox triage, CSV | VERIFIED / IN PR | #409, this PR (#269) |
| Reports (cross-campaign analytics + export), installs | IN PR | #481 (#290/#311) |
| Billing: wallet top-up (sandbox), payment result (server-verified), refunds, invoices | VERIFIED (E2E) / IN PR | #409 (#340) |
| Map radius/polygon | BLOCKED — no licence-free tile source approved; text selector instead | — |
