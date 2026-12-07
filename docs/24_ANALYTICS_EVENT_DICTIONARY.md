# 24 · Analytics event dictionary

Dictionary version 2 (3 Dec 2026): paid results and India dates added to section 7. Raise the number when a definition changes.

Status as of 26 Nov 2026, develop @ cd99712. Every event below was traced from the code that writes it. VibeLoop has
**no third-party analytics SDK**: there is no Firebase Analytics, Amplitude, Mixpanel or Segment in the mobile or admin app. All analytics are
first-party tables in Postgres, read by the admin dashboards. An event that isn't listed here isn't collected.

Conventions: times are epoch milliseconds (`*_at`, `at`); `day` is a `YYYY-MM-DD` string in UTC unless noted; ids are strings.

## 1. Product events

| Event (table) | Written by | Trigger | Fields | Dedup / caps | Switch | Read by |
|---|---|---|---|---|---|---|
| **Active day** (`active_days`) | `activity.touch`, called from `security.current_user` | Any authenticated API request | `user_id`, `day` (UTC), `first_at` | One row per user per day; per-process memo means at most one insert per user per day per process | none (always on) | `/admin/analytics/active`, `/retention`, `/funnel`, `/admin/bi/overview` |
| **Post view + watch time** (`post_views`) | `routes_signals` ← app `lib/views.ts` | Post on screen; batched every ~10 s or when the app goes to the background | `post_id`, `viewer_id`, `day`, `watch_ms`, `completed`, `pings`, `source` (feed / flicks / profile / search / share / other), `first_at`, `last_at` | One row per post, viewer and day. The first ping of the day adds 1 to `Post.views`. `watch_ms` is capped at 1 h. Own, hidden and not-visible posts are ignored. Batches hold at most 50 items | `features.watchEvents` (off → 403, the app stops sending) | Ranking (completion rate), creator insights, `/admin/signals/summary` |
| **App usage minutes** (`usage_days`) | `routes_wellbeing` ← app `lib/usage.ts` | Foreground time, sent every 5 min and when the app goes to the background | `user_id`, `day` (user's **local** day), `minutes` | Each report is 1–60 min; the daily total is capped at 1440 | `features.wellbeing` | User's own wellbeing chart and limits; not used in admin analytics |
| **Search query** (`search_history`) | `routes_search2` | Search v2 query by a signed-in user | `user_id`, `q` (normalised, ≤ 60 chars), `at` | One row per user per query; the newest 30 are kept | UNKNOWN (no switch check found in `routes_search2.py`) | User's own history (`/me/search-history`, deletable). **Not aggregated for analytics** |
| **Ad impression / click / view** (`ad_events`) | `routes_advertisers` `POST /ads/campaigns/{cid}/event` | App shows or taps a sponsored unit | `campaign_id`, `user_id`, `kind` (impression / click / view), `session`, `dedupe`, `cost` (minor units), `day`, `at` | Impressions are deduplicated per user, campaign and hour; clicks per user, campaign and day. Cost is capped by budget and wallet | Ads modules + money switches | Ad billing, campaign reports, Ads revenue |
| **Subscription lifecycle** (`subscription_events`) | `routes_subs` | Plan changes and the renewal job | `sub_id`, `kind` (renewed, expired, past_due, cancelled, cancel_scheduled, resumed, plan_change, renewal_due, renewal_link), `detail`, `by`, `at` | — | `features.subscriptions` (money) | Admin subscription views, user notices |
| **Status (Mood) view** (`status_views`) | `routes_social2` | Viewer opens a Mood | `status_id`, `viewer_id`, `at`, `moji` (reaction) | One per viewer per Mood | UNKNOWN | "Seen by" list |
| **Blink view** (`spark_views`) | Blinks routes | Viewer opens a Blink | `spark_id`, `viewer_id`, `at` | One per viewer per Blink | UNKNOWN | "Seen by" list |
| **Message receipt** (`message_receipts`) | Chat routes | Delivered or read | `message_id`, `user_id`, `delivered_at`, `read_at` | One row per message per member | `features.readReceipts` | Read ticks |


## 2. Security and audit events

| Event (table) | Kinds (from code) | Fields | Visible to |
|---|---|---|---|
| **Security events** (`security_events`) | sign_in, new_device, mfa_failed, recovery_code_used, recovery_codes_new, session_revoked, sessions_revoked, data_exported, deletion_scheduled, deletion_cancelled, appeal_sent, appeal_decided, restricted | `user_id`, `kind`, `detail` (≤ 300), `ip` (masked), `at` | The user (Account activity); staff with security permission |
| **Paper Trail** (`audit_log`) | 230 `audit(...)` call sites. Action names are `<area>.<verb>`; the largest areas are addons, town, auth, privacy, post, payout, media, config, store, refund, order, approval, ads | `actor` (handle or "system"), `action`, `detail`, `at` | Staff (audit.read) |
| **OTP requests** (`otp_requests`) | request / verify / rate-limited | identifier (≤ 200), ip, expiry, `used_at`; the code is stored only as an HMAC | Staff (Login Watch) |
| **Payment webhooks** (`webhook_events`) | per provider | `provider`, `event_id`, `at` (deduplication record only) | Internal |

## 3. Operational telemetry (not user analytics)

| Signal | Source | Stored | Read by |
|---|---|---|---|
| Request count, 4xx, 5xx, latency histogram per minute | `observability.MetricsMiddleware` | Redis when `REDIS_URL` is set, else per process | `/admin/observability`, alert rules (5xx > 2 %, p95 > 1.5 s, crash bursts, push failures, backup age) |
| Client crashes | app `lib/crash.ts`, admin, web → `POST /client-errors` | Recent list (scrubbed), rate-limited per IP | `/admin/observability` |
| Request log line | `middleware.RequestContextMiddleware` (`vibeloop.request`) | stdout / log shipping: request id, method, path, status, ms, user id | Ops (see doc 27 for retention) |
| Sentry | `observability.init_sentry` | Only if `SENTRY_DSN` is set | External |

## 4. Derived metrics (computed on read, not stored)

DAU/WAU/MAU and stickiness, retention cohorts (day or week), and the activation funnel (new → returned on another day → posted → messaged) come from `active_days` + `posts` + `messages`. Acquisition by day and country comes from `users.created_at` and `profile.country`. Watch time and completion come from `post_views`. All of this is computed in `routes_analytics.py` and `routes_bi.py`; staff accounts are excluded.

## 5. Privacy notes

- No content, routes, IPs or devices are stored in `active_days`.
- `post_views`, `usage_days` and `search_history` are personal data. Account erasure (`routes_trust.purge_user`) anonymises the `users` row rather than deleting it, so foreign-key cascades never run, and none of these tables is in `PURGE_DELETE`. **`active_days`, `post_views`, `usage_days` and `search_history` all stay after an account is erased** (finding F1 in doc 26; risk R-11 in doc 04). PR #80 fixes both erasure and export. **None of the three is in the data export** (`routes_trust.export_me` exports account, profile, settings, posts, comments, media, chats, devices and security events): a DPDP access-right gap.
- Analytics can't see message content. Encrypted chats are opaque even to the server.

## 6. Gaps

- No client event pipeline (screen views, button taps, onboarding step drop-off) — MISSING. Onboarding v2 drop-off and conversion tracking need one.
- No campaign / UTM attribution for installs — MISSING.
- No data warehouse or export. Analytics queries run on the primary database: watch the load (see SCALING.md).

## 7. Advertising events (Vibe Reach spec §16, 28 Nov) — what is counted, never invented
Paid campaigns (Adworks, `POST /ads/campaigns/{id}/event`, needs the short-lived sealed delivery token from `/ads/slot`):

| Event | Counted when | Dedupe | Charged | Denominator for rates |
|---|---|---|---|---|
| `impression` | the app drew the sponsored item | 1 per viewer per campaign per **hour**; per-session cap from ads policy | CPM campaigns, at the auction's cleared price | — |
| `click` | tap on the CTA / item | 1 per viewer per campaign per **day**; needs an impression | CPC bids | CTR = clicks ÷ impressions |
| `view` | ≥ 2 s on screen | 1 per viewer per day; needs an impression | CPV bids | — |
| `complete` | video watched to the end | 1 per viewer per day; needs a counted view | never | completion rate = complete ÷ view |
| `skip` | full-screen ad swiped away < 2 s (EM-16-014, PR #478) | 1 per viewer per day; needs an impression | never | skip rate = skip ÷ view |
| `invalid` (server-side) | token missing/expired, no impression, duplicate, session cap, inactive | 1 row per reason per viewer per hour | never | shown as "invalid traffic" by reason |

Paid results (`ad_billing_events`, features.adsOutcomeBilling, OFF by default), billed at the campaign's own bid and never part-billed:

| Result | Counted when | Dedupe | Bid |
|---|---|---|---|
| lead | a lead form sent from the ad | once per lead, ever | `cpl` |
| install | an `app_install` conversion attributed to the campaign | once per conversion, ever | `cpi` |
| download | a `download` conversion attributed to the campaign | once per conversion, ever | `cpd` |

Days: an ad event's `day`, the daily cap and the price estimate use the date in India (not UTC). An event-sign-up goal isn't measured yet and says so.

Unique reach = distinct signed-in viewers with ≥ 1 counted impression. Installs: store visit ≠ install ≠ first open (#311);
only provider-verified installs are reported as installs. Promotions (owned brands) use `/promos/events`:
serve (server), render, view2s, w5 (5 s of video, watch time — PR #421), click, skip, dismiss, hide, report, complete.
Lead forms (#269): view → start → submit → valid/invalid/duplicate; each response keeps its placement code.
Times: stored in UTC ms, shown in IST. Small groups (< 100) are folded or hidden in breakdowns and estimates.
