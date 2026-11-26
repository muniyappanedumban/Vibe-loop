# 12 · Migration plan and manifest

Alembic, `backend/migrations/versions`. **53 revisions**, head: `b4d8f2a6c0e3` (exactly one head is required; the migration token in vlq stops two sessions adding parallel heads).

## How migrations ship
1. A migration is written in a PR (one session holds the vlq migration token), checked with upgrade → downgrade → upgrade on a fresh database, and merged only after the full suite passes on the merge train.
2. On deploy, `deploy_staging.sh` takes a `vibeloop-predeploy-*` pg_dump when the diff contains a migration, then the api container runs `alembic upgrade head` on start.
3. Rollback: `alembic downgrade <previous rev>` inside the api container, then deploy the previous commit (see `30_DEPLOYMENT_ROLLBACK_PLAN.md`). If a downgrade would lose data, restore the pre-deploy dump instead.
4. Production: same flow plus a manual approval before `upgrade head`; long-running backfills run as separate jobs, never inside the migration.

## Manifest (apply order)

| # | Revision | Down revision | Description | File |
|---|---|---|---|---|
| 1 | `9026ba6f2526` | — | initial schema | `9026ba6f2526_initial_schema.py` |
| 2 | `ec7718784513` | `9026ba6f2526` | v2 identity chat towns | `ec7718784513_v2_identity_chat_towns.py` |
| 3 | `f0746c0c2d4e` | `ec7718784513` | creation studio media lens location story timer | `f0746c0c2d4e_creation_studio_media_lens_location_.py` |
| 4 | `600a45b81398` | `f0746c0c2d4e` | v3 money store ads video edit | `600a45b81398_v3_money_store_ads_video_edit.py` |
| 5 | `cb3326368432` | `600a45b81398` | v4 profiles uploads promos micro | `cb3326368432_v4_profiles_uploads_promos_micro.py` |
| 6 | `c3b719498aa5` | `cb3326368432` | v5 content hub reviews speakup | `c3b719498aa5_v5_content_hub_reviews_speakup.py` |
| 7 | `f903c71a3f8e` | `c3b719498aa5` | hardening: FK/order indexes, GIN member indexes, webhook replay table, private chat media grants | `f903c71a3f8e_hardening_indexes_webhook_replay_media_.py` |
| 8 | `1e57b9884649` | `f903c71a3f8e` | v6 realtime parity | `1e57b9884649_v6_realtime_parity.py` |
| 9 | `a7c1d2e3f4b5` | `1e57b9884649` | mood media (photo/video Moods) | `a7c1d2e3f4b5_mood_media.py` |
| 10 | `b8d2e4f6a1c3` | `a7c1d2e3f4b5` | login safety: sessions, TOTP secret, recovery codes, security events | `b8d2e4f6a1c3_login_safety.py` |
| 11 | `c3e5a7b9d2f4` | `b8d2e4f6a1c3` | trust & safety: media scan status, appeals, spam flags, hash blocklist, incidents | `c3e5a7b9d2f4_trust_safety.py` |
| 12 | `d4f6b8c0e2a5` | `c3e5a7b9d2f4` | addons batch 1: Daily Spark, Time Capsules, Kudos (Glow); Pacts, Hush Tab, Safe Arrival (Hush) | `d4f6b8c0e2a5_addons_batch1.py` |
| 13 | `e2b0c0d0a002` | `d4f6b8c0e2a5` | addons batch 2 (Glow): Vibe Meter, Streak Garden, Micro Challenges, Spotlight Wall, Hot Take Duels, Gratitude  | `e2b0c0d0a002_addons_b2.py` |
| 14 | `e2b0c0d0a003` | `e2b0c0d0a002` | addons batch 3 (Glow): Local Pulse, Skill Swap Board, Ask Box, Memory Lane, Goal Ladder, Wish Shelf | `e2b0c0d0a003_addons_b3.py` |
| 15 | `e2b0c0d0a004` | `e2b0c0d0a003` | addons batch 4 (Glow): Photo Prompt Weekly, Mentor Match, Hidden Gems, Recipe Box, Book Nook, Meetup Board | `e2b0c0d0a004_addons_b4.py` |
| 16 | `e2b0c0d0a005` | `e2b0c0d0a004` | addons batch 5 (Glow): Collab Canvas, Creator Office Hours, Fan Missions, Moodboard Pins, Time-Lock Polls, Tha | `e2b0c0d0a005_addons_b5.py` |
| 17 | `e2b0c0d0a006` | `e2b0c0d0a005` | addons batch 6 (Hush): Check-in Circle, Plan Board, Birthday Buddy, Ride Rota, Decision Dice, Gift Pool | `e2b0c0d0a006_addons_b6.py` |
| 18 | `e2b0c0d0a007` | `e2b0c0d0a006` | addons batch 7 (Hush): Chore Rotation, Watch Queue, Secret Santa, Lend Log, Habit Buddies, Trip Planner | `e2b0c0d0a007_addons_b7.py` |
| 19 | `e2b0c0d0a008` | `e2b0c0d0a007` | addons batch 8 (Hush): Emergency Card, Remind Them, Meeting Notes, Memory Jar, Kindness Streak, Quiet Reply | `e2b0c0d0a008_addons_b8.py` |
| 20 | `e2b0c0d0a009` | `e2b0c0d0a008` | addons batch 9 (Hush): Confession Box, Time Zone Board, Read-Later Shelf, Study Sprint, Shared Budget, Vote to | `e2b0c0d0a009_addons_b9.py` |
| 21 | `f1a2b3c4d5e6` | `e2b0c0d0a009` | schema sync json not null | `f1a2b3c4d5e6_schema_sync_json_not_null.py` |
| 22 | `e2b0c0d0a010` | `f1a2b3c4d5e6` | addons batch 10 (Glow): Sunrise Notes, Remix Relay, Neighbour Nod, Creator Polls Board, Compliment Cards, Even | `e2b0c0d0a010_addons_b10.py` |
| 23 | `e2b0c0d0a011` | `e2b0c0d0a010` | addons batch 11 (Glow): Playlist Pins, Two-Truths Game, Bucket Board, Throwback Thursday, Vibe Swap, Shoutout  | `e2b0c0d0a011_addons_b11.py` |
| 24 | `e2b0c0d0a012` | `e2b0c0d0a011` | addons batch 12 (Glow): Fit Check, Study Notes Exchange, Pet Corner, Local Deals Board, Daily Doodle Prompt, C | `e2b0c0d0a012_addons_b12.py` |
| 25 | `e2b0c0d0a013` | `e2b0c0d0a012` | addons batch 13 (Glow): Curious Corner, Wander Lists, Tongue Swap, Lend-a-Hand | `e2b0c0d0a013_addons_b13.py` |
| 26 | `e2b0c0d0a014` | `e2b0c0d0a013` | addons batch 14 (Hush): Night Owl Mode, Group Roles, Shared Shopping List, Polls with Deadlines, Voice Note No | `e2b0c0d0a014_addons_b14.py` |
| 27 | `e2b0c0d0a015` | `e2b0c0d0a014` | addons batch 15 (Hush): Expense Cards, House Rules, Place Note Drop, Countdown Together, Wake-up Buddy, Gratit | `e2b0c0d0a015_addons_b15.py` |
| 28 | `e2b0c0d0a016` | `e2b0c0d0a015` | addons batch 16 (Hush): Recipe Swap Chat, Workout Log Pair, Packing Kits, Mood Weather, Question of the Night, | `e2b0c0d0a016_addons_b16.py` |
| 29 | `e2b0c0d0a017` | `e2b0c0d0a016` | addons batch 17 (Hush): Silent Check, Shared Notes Pad, Group Anniversary, Poll of Plans | `e2b0c0d0a017_addons_b17.py` |
| 30 | `a7c3e91f4b20` | `e2b0c0d0a017` | multi-photo posts (posts.media) + scheduled posts (posts.publish_at) | `a7c3e91f4b20_post_media_schedule.py` |
| 31 | `b5d2e8f1a9c3` | `a7c3e91f4b20` | granular admin roles: staff_roles (role -> permission list) | `b5d2e8f1a9c3_staff_roles_matrix.py` |
| 32 | `c7e1a2b3d4f5` | `b5d2e8f1a9c3` | comments v2 (edit, pin), mood viewers + reactions, town bans | `c7e1a2b3d4f5_comments_v2_mood_views_town_bans.py` |
| 33 | `d8f2b3c4e5a6` | `c7e1a2b3d4f5` | echoes: 10-second voice reactions on posts | `d8f2b3c4e5a6_echoes.py` |
| 34 | `e9a3c4d5f6b7` | `d8f2b3c4e5a6` | blink chains (sparks.chain_id/chain_open) + canvas posts (posts.canvas) | `e9a3c4d5f6b7_blink_chains_canvas.py` |
| 35 | `f4b8c2d6e1a7` | `e9a3c4d5f6b7` | payments: refunds + recon_runs | `f4b8c2d6e1a7_refunds_recon_runs.py` |
| 36 | `a1c5e9b3d7f2` | `f4b8c2d6e1a7` | analytics active_days + Blink highlights | `a1c5e9b3d7f2_active_days_highlights.py` |
| 37 | `b2d6f0a4c8e1` | `a1c5e9b3d7f2` | search history + pg_trgm, wellbeing, copyright notices, Blink stickers | `b2d6f0a4c8e1_search_wellbeing_copyright_stickers.py` |
| 38 | `c3e7a1b5d9f2` | `b2d6f0a4c8e1` | commission rules, money ledger, payout holds | `c3e7a1b5d9f2_commission_rules_ledger.py` |
| 39 | `d4f8a2c6e0b3` | `c3e7a1b5d9f2` | pulse signals: post_views (per viewer per day views + watch time) | `d4f8a2c6e0b3_pulse_signals_post_views.py` |
| 40 | `e5a9b3d7f1c4` | `d4f8a2c6e0b3` | soundboard: sounds catalogue + post_sounds | `e5a9b3d7f1c4_soundboard_sounds.py` |
| 41 | `a7c2e6f0b4d8` | `e5a9b3d7f1c4` | subscription lifecycle + events | `a7c2e6f0b4d8_subscription_lifecycle.py` |
| 42 | `b8d3f7a1c5e9` | `a7c2e6f0b4d8` | adworks: advertisers, ad wallet, campaigns, ad events | `b8d3f7a1c5e9_adworks.py` |
| 43 | `c9e4a8b2d6f1` | `b8d3f7a1c5e9` | VibeLoop Earn: creator monetization, gift catalog, gifts, membership tiers, memberships | `c9e4a8b2d6f1_earn.py` |
| 44 | `d1a5f9b3e7c2` | `c9e4a8b2d6f1` | studio: drafts, rich replies, mood circle, hood watch | `d1a5f9b3e7c2_studio_drafts_rich_replies_mood_circle_hood_watch.py` |
| 45 | `e2f6b0c4a8d3` | `d1a5f9b3e7c2` | MC7 risk flags | `e2f6b0c4a8d3_risk_flags.py` |
| 46 | `f3a7c1d5b9e2` | `e2f6b0c4a8d3` | double-entry journal: journal_entries + journal_lines | `f3a7c1d5b9e2_journal.py` |
| 47 | `a4b8d2e6f0c3` | `f3a7c1d5b9e2` | maker-checker approval requests | `a4b8d2e6f0c3_approval_requests.py` |
| 48 | `b5c9e3f7a1d4` | `a4b8d2e6f0c3` | creator KYC + provider payout transfers | `b5c9e3f7a1d4_kyc_payout_transfers.py` |
| 49 | `c6d0f4a8b2e5` | `b5c9e3f7a1d4` | orbit map: orbit_shares (time-boxed friend location shares) + orbit_positions (last position only) | `c6d0f4a8b2e5_orbit_shares.py` |
| 50 | `d7e1a5b9c3f6` | `c6d0f4a8b2e5` | ADS-1 ad bids | `d7e1a5b9c3f6_ad_bids.py` |
| 51 | `e8f2b6c0d4a7` | `d7e1a5b9c3f6` | group calls (mesh, up to limits.groupCallMax people): group_calls | `e8f2b6c0d4a7_group_calls.py` |
| 52 | `a9c3e7f1b5d8` | `e8f2b6c0d4a7` | LS-3 GST snapshots + ADS-4 ad billing (billing profiles, invoices) | `a9c3e7f1b5d8_gst_ad_billing.py` |
| 53 | `b4d8f2a6c0e3` | `a9c3e7f1b5d8` | ADS-2 ad creatives + leads; widen ad_campaigns.type (profile_promotion is 17 chars) | `b4d8f2a6c0e3_ad_creatives_leads.py` |
