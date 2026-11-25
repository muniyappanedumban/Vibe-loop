# 02 · PR and task reconciliation

Every GitHub pull request in the repo, with its outcome and branch. Branch names carry the vlq task id (`task/<id>-<session>`). Regenerate with the command in this file's footer.

| PR | Outcome | Merged (UTC) | Branch | Title |
|---|---|---|---|---|
| #92 | open |  | `task/112-ad-measure` | ADS-3 ad measurement: conversions, attribution, A/B tests, insights, Ad Library (after #89) |
| #91 | open |  | `fix/privacy-exif-hsts-vibeloop1` | Privacy: strip photo EXIF/GPS on upload + HSTS + runbook fix |
| #90 | merged | 2026-11-25 23:32 | `task/79-finance-dash` | LS-4 finance position: billings vs settled vs recognised vs deferred (journal-backed) |
| #89 | merged | 2026-11-25 23:32 | `task/111-ad-formats` | ADS-2 ad formats + creative review + brand safety (after #81) |
| #88 | open |  | `task/ads-ui-vibeloop2` | #74 in-app ads (Glow only, Why/Hide/Report, Ad preferences) + #80 Admin Approvals inbox (after #87) |
| #87 | open |  | `task/kyc-ui-vibeloop2` | KYC-UI: creator payout details + admin KYC Desk (after GH #86) |
| #86 | open |  | `task/lifereel-vibeloop2` | #102 LifeReel UI: animated story cards, share/send, PDF, chat card (after #83, needs #71) |
| #85 | open |  | `task/docs-v7-dendo-ea` | v7 docs 04 19 22 24 25 26 27 from the code (vlq 109) |
| #84 | open |  | `task/docs-v7-vibeloop1` | v7 docs from code (OpenAPI 1028 ops, ERD, kill-switch grid, roles, screens) + owner tracker + admin authz sweep |
| #83 | open |  | `task/v7-small-vibeloop2` | Group call entry, push categories, search-engine opt-in (after #77) |
| #82 | merged | 2026-11-25 23:32 | `task/91-flake` | FLAKE-1: join background upload-scan threads before seed reset (tests only) |
| #81 | merged | 2026-11-25 23:32 | `task/78-gst-billing` | LS-3 GST snapshots + ADS-4 India ad billing (after #68) |
| #80 | open |  | `task/ent8-dpdp-dendo-ea` | DPDP guardian consent and nominee, legal-order intake, incident runbook (vlq 105, after 70) |
| #79 | open |  | `task/trending-sounds-vibeloop1` | Trending sounds (Reels-style audio trends) |
| #78 | merged | 2026-11-25 23:22 | `infra/webapp-vibeloop1` | Staging: user app web build at admin-staging/app/ |
| #77 | open |  | `task/motion-vibeloop2` | #103 Motion: spring press, count-ups, stagger, skeletons, celebrations — Reduce Motion aware (after V7-CHAT) |
| #76 | merged | 2026-11-25 23:07 | `fix/sec1-settings-vibeloop1` | SEC-1: members could overwrite server-owned settings (restriction/deletion/2FA) — fix |
| #75 | open |  | `task/v7-chat-vibeloop2` | V7-CHAT: delete for me, per-chat media/files/links, Speak Up categories (after V7-PROFILE) |
| #74 | open |  | `task/v7-profile-vibeloop2` | V7-PROFILE: profile video, mutuals, restrict/block/report, real highlights (after #63) |
| #73 | open |  | `task/106-searchrank-vibeloop1` | #106 Search priority ranking (exact > people you know > popular) |
| #72 | open |  | `task/104-site-vibeloop1` | #104 Public website: SEO, GEO and AI-search ready (JSON-LD, sitemap, llms.txt, privacy-gated) |
| #71 | open |  | `task/101-lifereel-vibeloop1` | #101 LifeReel: your history + stats, designed PDF, share to friends/chat |
| #70 | open |  | `task/92-grievance-dendo-ea` | IT Rules grievance SLA, compliance map, production keys checklist (vlq 92) |
| #69 | open |  | `task/100-push-vibeloop1` | #100 Push v2 + Glow activity notifications (likes, comments, mentions, follows) |
| #68 | merged | 2026-11-25 22:25 | `task/67-groupcalls-vibeloop1` | #67 Group calls in Hush groups (mesh WebRTC, up to 4) |
| #67 | merged | 2026-11-25 22:25 | `task/94-security-scan-dendo-ea` | Security scan script vlq 94 |
| #66 | merged | 2026-11-25 22:50 | `task/93-observability-vibeloop1` | #93 Observability: metrics, error capture, crash intake, live alerts, optional Sentry |
| #65 | merged | 2026-11-25 22:25 | `task/95-loaddr-vibeloop1` | #95 Load + DR on staging: measured SLO, restore drill RPO/RTO |
| #64 | merged | 2026-11-25 22:09 | `task/69-auction` | ADS-1 auction: CPM/CPC/CPV bids, quality score, second price, pacing, frequency caps |
| #63 | open |  | `task/v7-nav-vibeloop2` | V7-NAV: Glow home + Hush home, vivid Glow accent, one Hush entry, honest E2EE wording (after #62) |
| #62 | open |  | `task/v6-glow-vibeloop2` | V7-MEDIA: multi upload everywhere, per-item size/crop/filter editor, edit/delete own posts |
| #61 | merged | 2026-11-25 21:48 | `task/87-sandbox` | Staging money sandbox + one-click demo data (no provider keys needed) |
| #60 | merged | 2026-11-25 22:50 | `task/36-vitals-vibeloop1` | #36 Vitals: real system health for Admin (replaces demo cards) |
| #59 | merged | 2026-11-25 21:23 | `task/madeby-vibeloop2` | Maker credit: A product of Dendo · Crafted in Dharmapuri, Tamil Nadu |
| #58 | merged | 2026-11-25 21:13 | `task/89-orbit-vibeloop1` | #89 V7-ORBIT: Orbit Map (opt-in friend location sharing) + admin Maps & Location |
| #57 | merged | 2026-11-25 22:49 | `task/88-infra-vibeloop1` | #88 Staging without GitHub Actions: PUBLIC_API_URL, local APK script, runbook |
| #56 | merged | 2026-11-25 22:50 | `task/44-darkroom-vibeloop2` | Darkroom: per-item size, filter, light (follow-up to #51) |
| #55 | merged | 2026-11-25 19:44 | `task/84-vibeloop1` | #84 V7-MAPS: Places API + LocationPicker + Nearby |
| #54 | merged | 2026-11-25 20:35 | `task/68-payouts-kyc` | Provider payouts (RazorpayX / Cashfree Payouts) + creator KYC gate |
| #53 | merged | 2026-11-25 19:33 | `task/v6-tokens-vibeloop2` | v6 remodel 1/N: Harbor/Lagoon v6 palettes, money/track tokens, Segmented + StatStrip |
| #52 | merged | 2026-11-25 19:24 | `task/77-maker-checker` | LS-2 maker-checker: four-eyes approval for sensitive money actions |
| #51 | merged | 2026-11-25 19:21 | `task/44-darkroom-vibeloop2` | Darkroom API: crop/rotate/flip, stickers, drawing layers on Post.canvas |
| #50 | merged | 2026-11-25 19:07 | `task/76-journal` | LS-1 ledger spine: double-entry journal, immutable, postings for every money event |
| #49 | open |  | `task/34-onboarding-vibeloop2` | Onboarding v2 API: Vibe Quiz, interests, privacy presets, follow suggestions |
| #48 | merged | 2026-11-25 19:02 | `task/30-risk` | MC7: fraud & financial risk detectors, flags, review, auto payout holds |
| #47 | merged | 2026-11-25 18:23 | `task/63-demo-money` | Remove seeded demo money (no demo earnings, payout or paid order) |
| #46 | merged | 2026-11-25 18:14 | `task/35-calls-vibeloop2` | Calls v2: auto-reconnect, speaker/earpiece, in-call status |
| #45 | merged | 2026-11-25 18:39 | `task/45-46-vibeloop2` | Studio: Draftbox, Rich Replies, Mood Circle, Hood Watch (+ migration d1a5f9b3e7c2) |
| #44 | merged | 2026-11-25 18:41 | `task/51-refund-rail` | Refund Rail: provider refunds, refund webhooks, sync, nightly reconciliation |
| #43 | merged | 2026-11-25 17:56 | `task/63-vibeloop1` | Hide demo-only screens from users (Editor, Copilot, Live) |
| #42 | merged | 2026-11-25 17:56 | `task/64-vibeloop1` | Search - typo-tolerant hashtags and captions |
| #41 | merged | 2026-11-25 17:51 | `task/65-vibeloop1` | Staging - nightly database backups |
| #40 | merged | 2026-11-25 17:38 | `task/62-vibeloop1` | Remove committed screenshots folder |
| #39 | merged | 2026-11-25 18:07 | `task/61-vibeloop1` | Code structure - move addon batches into backend/app/addons |
| #38 | merged | 2026-11-25 17:25 | `task/60-vibeloop2` | Design refresh: Harbor (Glow) + Lagoon (Hush) look, floating dock, lighter type |
| #37 | merged | 2026-11-25 18:17 | `task/32-earn` | VibeLoop Earn: monetization approval, gifts, memberships (stacked on Adworks) |
| #36 | merged | 2026-11-25 18:16 | `task/52-adworks` | Adworks: business accounts, ad wallet, campaigns, review, delivery, reporting (stacked on #34) |
| #35 | merged | 2026-11-25 17:02 | `task/58-vibeloop1` | Admin - Sound Library page |
| #34 | merged | 2026-11-25 17:53 | `task/50-renewals` | Renewals: subscription lifecycle (cancel, renewal, grace, expiry, plan change, entitlements) |
| #33 | merged | 2026-11-25 16:55 | `task/59-vibeloop1` | Relay - coturn TURN server for staging calls |
| #32 | merged | 2026-11-25 16:45 | `task/57-vibeloop1` | Soundboard mobile - real Audio Studio, sound library, AudioPlayer |
| #31 | merged | 2026-11-25 16:44 | `task/41-vibeloop1` | Soundboard backend - sound catalogue, audio posts, Sound Library |
| #30 | merged | 2026-11-25 19:39 | `task/48-vibeloop2` | Glow polish: infinite scroll, Flicks server feed, Not interested, view pings, profile Highlights |
| #29 | open |  | `task/42-vibeloop1` | Orchard - iOS release pipeline (EAS to TestFlight) |
| #28 | merged | 2026-11-25 16:54 | `task/40-vibeloop1` | Quiet Stack - collapse repeat notifications |
| #27 | merged | 2026-11-25 17:18 | `task/53-books` | Books: payouts on the ledger (P0 fix), liability, statements, settlement reports |
| #26 | merged | 2026-11-25 16:34 | `task/38-vibeloop1` | Pulse Signals: real post views + watch time |
| #25 | merged | 2026-11-25 16:52 | `task/55-vibeloop2` | Mission Control: Business Intel (acquisition, engagement, creators, monetisation, funnel) |
| #24 | merged | 2026-11-25 18:43 | `task/33-ranking` | Ledger L3 feed ranking and feed v2 |
| #23 | merged | 2026-11-25 17:25 | `task/24-25-vibeloop2` | Mission Control: Marketing role, admin route guard test, Finance Centre |
| #22 | merged | 2026-11-25 15:59 | `task/31-ledger` | Ledger L1 commission rules and creator ledger |
| #21 | merged | 2026-11-25 16:00 | `task/39-vibeloop1` | Switchboard v2: kill switches for new modules + wellbeing usage |
| #20 | merged | 2026-11-25 15:57 | `task/23-vibeloop2` | Admin: Sticker Watch — Blink sticker moderation |
| #19 | merged | 2026-11-25 15:35 | `task/16-vibeloop2` | Admin: Refund Desk, Reconcile, Pulse Analytics, Copyright Desk |
| #18 | merged | 2026-11-25 15:34 | `feature/vibeloop3-admin-stickers` | Admin: Blink sticker moderation endpoints |
| #17 | merged | 2026-11-25 15:31 | `task/21-vibeloop1` | Deploy staging: don't queue server deploys behind APK builds |
| #16 | merged | 2026-11-25 15:38 | `feature/vibeloop3-mobile-ui` | Mobile UI for privacy dashboard, wellbeing, creator insights, Blink archive/highlights/stickers, copyright, search v2 |
| #15 | merged | 2026-11-25 15:26 | `task/19-vibeloop1` | API image: add ffmpeg (render worker) |
| #14 | merged | 2026-11-25 15:23 | `task/14-vibeloop2` | Video render worker: real trim/speed, faststart H.264, poster frames |
| #13 | merged | 2026-11-25 15:09 | `feature/payments-recon` | Payments recon, analytics, highlights, search v2, creator insights, wellbeing, copyright, Blink stickers |
| #12 | merged | 2026-11-25 14:59 | `feature/vibeloop2-batch` | Feature batch: social v2, signature features, responsive + icon refresh |
| #11 | merged | 2026-11-25 13:31 | `task/10-vibeloop1` | Staging APK: Gradle cache + arm64-only |
| #10 | merged | 2026-11-25 13:25 | `task/9-vibeloop1` | CI: parallel backend tests (pytest-xdist, DB per worker) |
| #9 | merged | 2026-11-25 13:07 | `dev-db-no-host-port` | Dev compose: stop publishing Postgres on 5432 |
| #8 | merged | 2026-11-25 10:11 | `admin-responsive` | Admin panel: mobile responsive |
| #7 | merged | 2026-11-25 09:41 | `fix-presence-offline` | Fix presence: users could stay 'online' after disconnecting |
| #6 | merged | 2026-11-25 09:08 | `ci-test-timeout` | CI: per-test timeout to catch the hanging backend test |
| #5 | merged | 2026-11-25 07:24 | `firebase-push` | Enable push: Expo project + Firebase config |
| #4 | merged | 2026-11-25 05:11 | `fix-apk-java` | Fix APK job: drop gradle cache before prebuild |
| #3 | merged | 2026-11-25 04:53 | `staging-apk` | Staging APK build in CI + update actions |
| #2 | merged | 2026-11-25 03:53 | `ci-setup` | Add CI and staging auto-deploy |
| #1 | merged | 2026-11-24 16:30 | `local-work-nov24` | Local work nov24 |

Regenerate: `gh api "repos/<owner>/<repo>/pulls?state=all&per_page=100" -q '.[] | [.number,.state,(.merged_at//""),.head.ref,.title] | @tsv'`.
