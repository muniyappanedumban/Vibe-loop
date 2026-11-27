# Growth and retention roadmap

Status as of 27 Nov 2026, develop @ 0fdd767. This doc covers what VibeLoop has today for activation, cold start, invites,
notification fatigue, retention measurement and re-engagement, plus a phased plan with experiments. Everything below was
traced from `backend/app`, `mobile/src`, `admin/src` and `backend/tests`.

Status words: **VERIFIED COMPLETE** (a test in `backend/tests` proves it, and the test is named) · **PARTIALLY COMPLETE** ·
**MISSING** · **BROKEN** · **NOT APPLICABLE** · **BLOCKED** (the external blocker is named). Every metric target, threshold
and experiment below is **PROPOSED** unless it is quoted from code.

Related docs (linked, not repeated here): [24_ANALYTICS_EVENT_DICTIONARY.md](24_ANALYTICS_EVENT_DICTIONARY.md) (every event
collected, and the gaps in §6) · [14_PULSE_SCORE_AND_VIRAL_ENGINE.md](14_PULSE_SCORE_AND_VIRAL_ENGINE.md) ·
[21_REALTIME_NOTIFICATIONS_CALLS.md](21_REALTIME_NOTIFICATIONS_CALLS.md) · [13_API_CONTRACTS.md](13_API_CONTRACTS.md) ·
[01_FEATURE_GAP_REGISTER.md](01_FEATURE_GAP_REGISTER.md) (G-06) · [05_IMPLEMENTATION_ROADMAP.md](05_IMPLEMENTATION_ROADMAP.md)
(blockers A1–A14) · [SEO_GEO.md](SEO_GEO.md) · [SCALING.md](SCALING.md).

## 1. Summary

The server side is strong. Onboarding v2, interest-aware ranking with a user-owned Feed Dial and "Not interested",
notification grouping, per-category push switches, quiet hours, wellbeing limits, retention cohorts, the activation funnel and
the BI overview are all built and tested. The gaps are on the client and in measurement. The mobile app doesn't call the
Onboarding v2 API. There is no referral programme, no install attribution and no client event pipeline. The post share link
the app sends points to a path the site doesn't serve. There's no re-engagement or digest sender and no product
experiment framework.

## 2. Today's state

| # | Area | Item | Status | Evidence |
|---|---|---|---|---|
| 1 | Onboarding | Onboarding v2 API (steps, Vibe Quiz, interests, privacy presets, suggestions, bulk follow, progress) | VERIFIED COMPLETE | `routes_onboarding.py` (`STEPS`, `quiz`, `put_interests`, `privacy_preset`, `suggestions`, `follow_many`, `progress`). Tests: `test_onboarding_v2.py::test_onboarding_flow`, `::test_onboarding_admin_switches` |
| 2 | Onboarding | Mobile Onboarding v2 screens | MISSING | `mobile/src/screens/Onboarding.tsx` is the pre-sign-in intro (3 slides → Sign in). No file in `mobile/src` or `admin/src` calls `/onboarding*`, `/me/interests` or `/me/privacy-preset`. Doc 01 G-06 says "mobile in progress" (vlq #34) |
| 3 | Onboarding | Admin step control | VERIFIED COMPLETE | `defaults.onboarding.steps` in the config layer, `features.onboardingV2`. Test: `test_onboarding_admin_switches` |
| 4 | Cold start | Follow suggestions (interest match, then popular creators; skips blocked, hidden and suspended accounts) | VERIFIED COMPLETE (API) | `routes_onboarding.suggestions`. Test: `test_onboarding_flow`. Only reachable through onboarding. There's no "people you may know" outside it (`/search/suggest` completes search queries) |
| 5 | Cold start | Chosen interests feed ranking | VERIFIED COMPLETE | `ranking.features`: `category` = 1.0 when `post.interest` is in the user's chosen interests, otherwise liked-interest share. Test: `test_why.py::test_why_reasons_follow_dial_topic_fresh` ("You picked Cricket as an interest") |
| 6 | Cold start | Explicit policy for a user with no follows or interests | PARTIALLY COMPLETE | The score falls back to recency, engagement quality and completion (`ranking.score`, weights in `ranking.DEFAULTS`). There's no dedicated new-user mix. Diversity re-rank: `test_ranking.py::test_foryou_relationship_diversity_and_snapshot` |
| 7 | Cold start | Feed Dial (friends ↔ discovery, calm ↔ hype) | VERIFIED COMPLETE | `ranking.score` (`friendsDial`, `hypeDial`), `PUT /me/feed-dial`, mobile `Social.tsx`. Test: `test_why_reasons_follow_dial_topic_fresh`. The quiz suggests a dial (`test_onboarding_flow` asserts `feedDial`), but no client applies it (row 2) |
| 8 | Cold start | Not interested (post, author, topic) and "Why am I seeing this" | VERIFIED COMPLETE | `routes_ranking` `/posts/{pid}/not-interested`, `/me/not-interested`, `/posts/{pid}/why`, mobile `Social.tsx`. Tests: `test_ranking.py::test_not_interested_and_why`, `test_why.py::test_why_never_exposes_integrity_signals` |
| 9 | Invites | App-level referral programme (codes, credit, attribution) | MISSING | No referral, referrer or invite-code model for accounts (`grep -i referr` in `backend/app` finds only the `Referrer-Policy` header) |
| 10 | Invites | Town invite codes (rotate, revoke, notify) | VERIFIED COMPLETE | `routes_chat.invite` (`/towns/{tid}/invite`, audited). Test: `test_v2.py::test_towns` |
| 11 | Invites | Loop (draft test crew) invites | PARTIALLY COMPLETE | `main.py` `POST /loops/{loop_id}/invite` (24 h code). No dedicated test asserts expiry or one-time use |
| 12 | Invites | MyCode QR ID card and share | PARTIALLY COMPLETE | `mobile/src/chat/screens/People.tsx` `MyCode` shows a QR for `https://vibeloop.app/<@handle>`, and the site serves `/@{handle}` (`public_site.py`). Scanning is `CNotReady` ("ScanMe"). The domain isn't live: BLOCKED on A6 (domain + DNS) |
| 13 | Invites | Post share link | BROKEN | `mobile/src/screens/Micro.tsx` `shareOutside` builds `https://vibeloop.app/d/<postId>`, but `public_site.py` serves `/p/{pid}`; no `/d/` route exists. Share count: `main.share` (`POST /posts/{pid}/share`, audited), with no landing-side attribution |
| 14 | Invites | Android App Links / deep links | BLOCKED | `public_site.assetlinks` returns `[]` until `ANDROID_SHA256` is set. Scheme `vibeloop` in `mobile/app.json`. Blocked on A6 (domain) and the release signing key |
| 15 | Invites | Install / campaign (UTM) attribution | MISSING | Doc 24 §6 |
| 16 | Fatigue | Notification grouping (Quiet Stack) | VERIFIED COMPLETE | `notice_grouping.py` (`GROUPABLE`, `DEFAULT_WINDOW_MIN` 360). Tests: `test_notice_dedup.py::test_reactions_on_same_post_collapse`, `::test_actionable_kinds_never_grouped`, `::test_admin_switch_off` |
| 17 | Fatigue | Push categories (messages, calls, social, money, location, account) | VERIFIED COMPLETE | `push.CATEGORY` and `push._send`, `GET/PUT /me/push-prefs`, mobile `System.tsx`. Test: `test_social_notify.py::test_push_categories_prefs_and_channel` |
| 18 | Fatigue | Quiet hours | VERIFIED COMPLETE | `push.in_quiet_hours` (checked in `_send`), set from Hush settings (`routes_hush_settings`, mobile `HushSettings.tsx`). Tests: `test_v6.py::test_push_tokens_and_dm_push` (asserts `in_quiet_hours`), `test_hush_settings.py::test_patch_persists_and_partial_merge` |
| 19 | Fatigue | Daily push budget / frequency cap per user | MISSING | `push._send` checks quiet hours, category and Hush gate only. There's no per-day count |
| 20 | Fatigue | Wellbeing (daily limit, break reminder, bedtime, quiet mode) | VERIFIED COMPLETE | `routes_wellbeing.py`, mobile `lib/usage.ts`, `Insights.tsx`. Tests: `test_wellbeing.py::test_usage_and_limit`, `::test_bedtime_window_wraps_midnight` |
| 21 | Retention | DAU/WAU/MAU, retention cohorts, activation funnel (new → returned → posted → messaged) | VERIFIED COMPLETE | `routes_analytics.py` `/admin/analytics/active`, `/retention`, `/funnel`, admin `App.tsx`. Tests: `test_analytics_highlights.py::test_dau_wau_mau_and_permissions`, `::test_retention_cohorts`, `::test_funnel`, `::test_request_marks_user_active_once_per_day` |
| 22 | Retention | BI overview (acquisition, engagement, creators, monetisation, funnel to paid) | VERIFIED COMPLETE | `routes_bi.py` `/admin/bi/overview`, admin `pages/BiPage.tsx`. Tests: `test_bi.py::test_bi_overview`, `::test_bi_needs_analytics` |
| 23 | Retention | Onboarding step drop-off | MISSING | `routes_onboarding.progress` overwrites `social.onboarding.step` and `doneAt`, so there's no per-step event history. Doc 24 §6 |
| 24 | Retention | Churn definition and at-risk segments | MISSING | No churn or lapse query in `routes_analytics` or `routes_bi`. (`routes_retention.py` is the *data*-retention policy, not user retention) |
| 25 | Re-engagement | Daily digest | PARTIALLY COMPLETE | The `digest` preference (`off` or `daily`) is stored (`routes_wellbeing.py`, field covered by `test_wellbeing.py::test_defaults_and_update`), but no job sends a digest (grep finds no sender). Night Owl holds pushes overnight and sends one digest: `addons/routes_addons_b14.owl_digest`, test `test_addons_b14.py::test_night_owl` |
| 26 | Re-engagement | LifeReel (personal recap, share card, PDF) | VERIFIED COMPLETE | `routes_lifereel.py`, mobile `LifeReel.tsx`. Tests: `test_lifereel.py::test_live_stats_and_pdf`, `::test_share_friends_only_sections_and_delete`, `::test_link_share_expiry_and_send_to_chat` |
| 27 | Re-engagement | Streaks and habits (Streak Garden, chat streak, Habit Buddies, kindness streak) | VERIFIED COMPLETE | `addons/routes_addons_b2.py`, `b14`, `b7`, `b8`. Tests: `test_addons_b2.py::test_streak_garden`, `test_addons_b14.py::test_chat_streak`, `test_addons_b7.py::test_habit_buddies`, `test_addons_b8.py::test_kindness_streak` |
| 28 | Re-engagement | Lapsed-user win-back push or email | MISSING | No dormant, lapsed or win-back logic in `backend/app` |
| 29 | Measurement | Client event pipeline (screens, taps, step drop-off) | MISSING | Doc 24 §6: first-party tables only, no client events |
| 30 | Measurement | Product A/B experiments (non-ads) | MISSING | Only ads experiments exist: `routes_ad_measure` `AdExperiment`, test `test_ad_measure.py::test_ab_test_splits_viewers_and_reports` |
| 31 | Measurement | Analytics off the primary DB | MISSING | Doc 24 §6 (no warehouse); load note in SCALING.md |

## 3. Growth loops (current wiring)

- **Content share loop.** Share a post, a friend opens it, the friend installs. BROKEN at the link (row 13) and unmeasured
  past `post.shares` (row 15).
- **Identity loop.** MyCode QR → `/@handle` page → follow. Waiting on the domain (row 12) and QR scanning.
- **Community loop.** A Town invite code brings a new member, who then gets their own friends to join. Works (row 10), but
  invited sign-ups aren't attributed.
- **Recap loop.** A shared LifeReel snapshot reaches friends or anyone with the link. Works (row 26). Snapshot views aren't counted.

## 4. Roadmap (all milestones, metrics and experiments PROPOSED)

Severity runs from S0 (critical) to S3 (minor) and priority from P0 to P3. Size is MICRO, S, M, L or XL. Owners are vibeloop1
(infra), vibeloop2 (app and admin UI), vibeloop3 (money and ads), dendo-ea (platform and validation) and Owner.

### Phase 1: Fix and wire what exists

| ID | Item | Owner | Depends on | Sev | Pri | Size | Acceptance criteria | Tests |
|---|---|---|---|---|---|---|---|---|
| GR-01 | Fix the post share URL: use `/p/<id>`, or add a `/d/{pid}` alias in `public_site.py` | vibeloop2 (+ dendo-ea if alias) | none (live use waits on A6) | S1 | P0 | MICRO | Shared links open the public post page, private posts stay gated | existing: `test_public_site.py::test_privacy_gates`; to add: `test_share_link_path_resolves` |
| GR-02 | Mobile Onboarding v2 after sign-up: quiz → interests → privacy preset → Feed Dial (applies the quiz suggestion) → follow suggestions → push opt-in. Resumes from `progress` | vibeloop2 | vlq #34 | S1 | P0 | M | A new account sees the admin-configured steps; skipping is allowed; `done` is set | existing: `test_onboarding_flow`; to add: mobile e2e in `scripts/e2e-mobile.mjs` |
| GR-03 | Onboarding step events: append-only `onboarding_events` (step, action, at), plus an admin step drop-off funnel | dendo-ea | GR-02 | S2 | P1 | S | Per-step reach and skip % visible in the admin console | to add: `test_onboarding_step_funnel` |
| GR-04 | Daily digest sender that honours `digest=daily`, quiet hours, categories and `notice_grouping` | dendo-ea | none | S2 | P1 | S | At most one digest per local day, never in quiet hours, nothing when the digest is empty | to add: `test_daily_digest_respects_prefs` |
| GR-05 | Per-user push budget, with actionable kinds exempt (same list as `notice_grouping` never-grouped) | dendo-ea | none | S2 | P1 | S | Social pushes over the budget become notice-only (PROPOSED: 8 social pushes per local day) | to add: `test_push_daily_budget` |

### Phase 2: Measure

| ID | Item | Owner | Depends on | Sev | Pri | Size | Acceptance criteria | Tests |
|---|---|---|---|---|---|---|---|---|
| GR-06 | First-party client event endpoint: batched, allow-listed event names, no content, teen-safe, under a kill switch. Added to doc 24 | dendo-ea + vibeloop2 | DPDP notice (A9, BLOCKED for prod) | S1 | P1 | M | Events land deduplicated; unknown names → 400; switch off → 403; covered by erasure and export | to add: `test_client_events_ingest_and_purge` |
| GR-07 | Churn and lapse segments in BI: lapsed 7/14/30 days, resurrected, cohort by onboarding path | dendo-ea | GR-03 | S2 | P2 | S | `/admin/bi/overview` returns the segments; staff and demo accounts excluded | existing: `test_bi_overview`; to add: `test_bi_lapse_segments` |
| GR-08 | Product experiment framework: deterministic user split (reusing the `routes_ad_measure.arm_of` pattern), exposure log, readout | dendo-ea | GR-06 | S2 | P2 | M | 2–4 arms, sticky assignment, readout with a confidence figure, admin stop button | pattern: `test_ab_test_splits_viewers_and_reports`; to add: `test_product_experiment_assignment` |
| GR-09 | Move analytics reads to a replica or warehouse | vibeloop1 | A7 AWS IAM (BLOCKED) | S2 | P2 | L | BI and analytics queries don't hit the primary | to add: config test |

### Phase 3: Loops

| ID | Item | Owner | Depends on | Sev | Pri | Size | Acceptance criteria | Tests |
|---|---|---|---|---|---|---|---|---|
| GR-10 | Referral codes: per-user invite link, `referred_by` at sign-up, abuse caps (reusing `ratelimit` buckets). Optional rewards only after a money/legal decision | dendo-ea + vibeloop2; vibeloop3 if rewarded | GR-06; rewards: Owner + A9 | S2 | P2 | M | Sign-up via link records the referrer once; no self-referral; per-user cap | to add: `test_referral_attribution_and_caps` |
| GR-11 | QR scan (ScanMe) and App Links | vibeloop2 + vibeloop1 | A6 domain, release key (BLOCKED) | S3 | P2 | S | Scanning a MyCode opens the profile in the app | existing: `test_public_site.py::test_privacy_gates`; to add: `test_assetlinks_with_fingerprint` |
| GR-12 | Install/UTM attribution on the landing site and the first app open | vibeloop2 + dendo-ea | GR-06, A6 | S2 | P2 | S | Source, medium and campaign stored on first open; aggregate report only | to add: `test_install_attribution` |
| GR-13 | Win-back push for lapsed users (one per lapse, honours prefs and budget) | dendo-ea | GR-05, GR-07 | S2 | P3 | S | One message per lapse window; opt-out respected; measured by GR-08 holdout | to add: `test_winback_once_per_lapse` |
| GR-14 | "People you may know" outside onboarding (mutual friends + interests) | dendo-ea + vibeloop2 | none | S3 | P3 | S | Never shows blocked, hidden or suspended users (same rules as `suggestions`) | to add: `test_pymk_privacy_rules` |

## 5. Metrics (all PROPOSED; none is defined in code today except the funnel steps)

| Metric | Definition | Source today | PROPOSED target |
|---|---|---|---|
| Activation | New account that follows ≥ 3 people and views ≥ 10 posts within 24 h | `post_views`, `edges` (no single query) | 40% |
| Onboarding completion | `doneAt` set ÷ accounts that started | `social.onboarding` (no history) → GR-03 | 70% |
| D1 / D7 / D30 retention | Cohort cells from `/admin/analytics/retention?unit=day` | VERIFIED (row 21) | 45% / 25% / 12% |
| Stickiness | DAU ÷ MAU | `/admin/analytics/active` | 30% |
| Share-to-visit rate | Visits from share links ÷ shares | not measurable → GR-01 + GR-12 | baseline first |
| Push opt-out rate | Accounts with any category off ÷ accounts with a token | `settings.push` (no report) | < 15% |
| Referral K-factor | Referred sign-ups ÷ active users per month | not measurable → GR-10 | baseline first |

## 6. Experiments (PROPOSED; need GR-08)

1. Onboarding length: 10 steps vs 5 (welcome, quiz, interests, follow, done) → onboarding completion and D7.
2. Quiz-suggested Feed Dial auto-applied vs left at default → D7 and "Not interested" rate.
3. Cold-start mix: popular-creator boost for users with fewer than 3 follows vs the current scoring → D1 and session length.
4. Digest timing: evening vs morning local time → digest open rate and push opt-out.
5. Push budget: 8 vs 12 social pushes per day → D7 vs opt-out (guardrail: opt-out must not rise).

## 7. Top MISSING / BROKEN items

1. BROKEN: the post share link `vibeloop.app/d/<id>` points to a path the public site doesn't serve (row 13).
2. MISSING: mobile Onboarding v2 screens; the tested API goes unused (row 2).
3. MISSING: client event pipeline and onboarding step drop-off, so activation can't be measured (rows 23, 29).
4. MISSING: referral programme and install/UTM attribution (rows 9, 15).
5. MISSING: daily digest sender, push budget and win-back (rows 19, 25, 28).
6. MISSING: product A/B framework; only ads have one (row 30).
