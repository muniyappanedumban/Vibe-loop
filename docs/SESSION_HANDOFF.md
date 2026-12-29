# Session handoff log

Each session appends: changed files/PRs, tests, migrations, flags, known issues, next task. Newest first.

## 2026-12-29: faults in the admin panel
- `after_restore --check --sign-out` signed everybody out for real and kept what it had only looked at: `end()` commits. Looking now changes nothing and says `signInsToEnd`.
- Joining and fees, "More settings": the panel stopped at the eight Catering kinds that `catering_money.py` adds to `join_fee.CODE`. A kind the panel doesn't know keeps the server's name (`joinModel.kindWords`).
- Shop desks: "Add a fee" and "Add a plan" show their fields at once (`shopDesk.opensAtOnce`). They were behind a second press of the same button.
- Price limits (owner, 29 Dec): `jobs.professional_verification_review` up to ₹49 (`CODE_RANGE`), smallest campaign ₹100 and CPM ₹150 beside the old amounts (`OWNER_ALSO`). No live price changes by itself: two people still publish.
- All prices shows the section "sites". RAJI plans: `saved` and "Keep these prices", because the sample prices count as missing until somebody saves them.
- No migration, no new switch. Tests: `test_owner_prices_dec29.py`, `test_after_restore.py`, admin `workPricing`, `joiningFees`, `shopDesk`.
- Next: set the new prices only after this version is live: older code lowers ₹49 to ₹9 again.

## 2026-12-26 — vibeloop4 (chat "vl4b"): Handy answers, the 240 small answers the owner approved on 26 Dec
- What it is: 240 answers in 24 parts. 148 are pages people open (Me > Handy answers, or a small row on twenty pages), 62 work by themselves inside the pages, 30 are for staff. All sums are done on the phone; nothing a person types is sent.
- Ref: refs/keep/vl4b-eng-1 (all parts and the first repairs; one commit for each part). No migration: rules in KV `appcfg handy`, a person's choices in KV `handyme`.
- Switches, all OFF: `handy` (main) and one for each part, `handyFeed` … `handyHome` (backend/app/handy_keys.py). Each single answer has its own rules in Admin > Handy answers: on or off, share of people, states, kinds of people, plan, start and end, uses a day, one number, second yes, undo, "why does this person not see it".
- Files: rules `mobile/src/handy/lib/` (exact copy in `admin/src/handy/lib/`, plus `desk.ts` for staff), help inside pages `mobile/src/handy/live/`, server `handy.py`, `handy_live.py`, `handy_real.py`. After a change of a name or a line run `admin/scripts/handy-list.mjs`; `admin/test/handy.test.ts` turns red when the two copies or the server's list differ.
- Tests: `backend/tests/test_handy.py`, `test_handy_live.py`, `mobile/test/handy.test.ts`, `admin/test/handy.test.ts`; added to `test_drafts.py`, `test_raji_trust.py`, `pushChannels.test.ts`.
- Known: "Warm-phone care" waits, because the phone tells its temperature to a new native build only. Seventeen answers help inside a part with its own switch (RAJI, Shop, UPI in chat, chat games, film sizes, drafts); the admin reads which one next to the answer (`ALSO` in handy_keys.py).
- Next: the temperature reader at the next app build, then take "fast-warm-phone-care" out of `WAITS`.

## 2026-11-28 (evening) — vibeloop6 (QA + security + CAT10K/calls)
- Merged (owner, direct): #426 #427 #429 #431 (CI green). Stopped at #433: Actions billing-blocked (jobs fail with 0 steps).
- Open PRs (mine): CAT10K stack #433→#444 (no migrations); #466 Cutroom mix (after #369); #470 group-call rooms + LiveKit
  SFU above 6, web client (after #319 + #284); #484 Vibe Reach §24 acceptance harness; #486 planner escape fix;
  #494 India-only §02 base (vibeloop3 stacks); #495 §14 support contact + BLOCKER_REGISTER + TEST_EVIDENCE (this PR);
  #497 India pricing gate + §10 acceptance; #500 social spec T1–T28 harness.
- Owner decisions recorded (.coord): Hush ads = ADMIN-CONTROLLED (off by default; OWNER_DECISION_HUSH_ADS_CONFIRMED);
  P-07 user prices/budgets/targets within admin min–max ranges, ₹1–₹9 = platform fee only (OWNER_DECISION_USER_PRICE_RANGES).
- Security reviews signed off (comments on PRs / sent to owners): Sealed #293/#318, backup #452, refresh tokens #368,
  Hush ads #485/#487, deep links #339 (Host-header injection found + fixed), media rights #325, passport #331,
  finance perms #318-perms, website switches #310 (default-off = written deploy step).
- Verification: develop b7274465 814/3 (3 = local reportlab only); wave-1 68f1ec61 1009/2 (brands fixed in 0a566ecd,
  pulse flaky under -n 4); staging 0a566ecd read-only security pass (admin 401, CORS, headers, Hush ad-free, robots).
- Known issues: test_pulse::test_retention_and_api_usage flaky under xdist; media download watermark is a label only
  (not burned in) — paid watermark-free SKU must stay off; price publish maker-checker only when MC switch on;
  money step-up only when security.stepUp on.
- Next task (vibeloop6): re-run #500 / #497 / #484 as lanes land; add the P-07 admin-range gate test once vibeloop3's
  range type exists; native LiveKit for #470 only after owner OK + device test window.

## 2026-11-28 (day) — vibeloop1 (coordinator)

- Owner directives: "complete execution across VibeLoop 1–6" (summary .coord/OWNER_DIRECTIVE_COMPLETE_EXECUTION_2026-11-28.md):
  no merging PRs, no deploy, batch pushes, old pending work first, one checklist. Owner OK'd: closing #327/#337/#375
  (already on develop), each session merging develop into its own branches, colour studio + shareable themes (#423).
- Merge guide for the owner: .coord/MERGE_ORDER.md (stacks, 19 migration PRs in token order, independent PRs). Develop
  migration head is still d2a4b6c8e0f1. Fixed a real id clash: Blueprint migration is now bbce524573b6.
- Built today (all open PRs, focused tests on a private Postgres):
  Glow Live #284 — reactions, replay, questions, votes, audio rooms, Live Shield, guests, moderators, analytics, shared
  room_token(sources) used by vibeloop6's group calls #470. Blueprint #304 — 41 components, screen settings, testers,
  last-known-good, emergency rollback, export/import, admin phone preview. Resilience #326 — safe retries with backoff.
  Tests/QA — #406 app unit tests, #407 language packs, #415 DR drill (1M posts: restore 12.9 s), #416 feature test
  matrix (672/680 calls tested), #425 untested routes + tier-cap and Loop-clone bug fixes, #445 every screen with the
  server down/slow (0 problems; Cashout ₹0 bug fixed), #394 placeholder scan + unused routes, #387 a11y (200/242 clean),
  #411 CI + Caddy for the advertiser portal.
- Open for the owner: GitHub Actions billing (nothing can merge on green); self-hosted voice/translation #453–#455
  (server RAM); brand colour shades (A11Y-2); a multi-language word filter; AWS connector on the wrong account.

## 2026-11-28 (early) — vibeloop1
- CI still billing-blocked (every job fails in 2-3 s). Nothing merged since #265. I hold the migration token for #269 -> #284.
- New PRs: #325 config history + rollback; #326 circuit breakers + dead-letter queue (migration c8e0a2b4d6f9, end of line);
  #329 crash-free sessions + availability vs targets; #332 navigation check (0 unregistered); #350 network/offline e2e (6/6)
  + CI e2e job + 30-min soak (PASS: 88,997 req, 0 errors, RSS flat); #357 compression (2G first screen 51 s -> 15 s);
  #362 secret scan + migration round trip (66 revisions) + PR template.
- Sealed E2EE (#293): steps 1-3 done and verified end to end (two real Olm/Megolm machines, message via the chat API);
  vibeloop2's chat wiring #318 stacks on it. Native (step 4) and independent review still to do.
- Parked: lazy-loading screens (-11% bundle, broke post-sign-in navigation on web) — saved in scratchpad, not in any PR.
- Owner actions found: restrict the Firebase Android API key to app.vibeloop.mobile; external uptime probe; Actions billing.
- Next: stress results into #350; then EM-24-013 crypto checks, remaining EM-24/25 partials.

## 2026-11-27 (late night) — vibeloop1
- Owner directive: continuous execution, any session may merge own PRs on green, NO deploy (.coord/OWNER_DIRECTIVE_CONTINUOUS_EXECUTION.md).
- BLOCKER: GitHub Actions jobs fail in 1 s with no steps since ~17:38 UTC (billing). Nothing can merge until the owner fixes it.
- Merged earlier today: #264 Glow gate, #276 switch enforcement, #280 web sign-in, #288 livekit-client (web), #252 QR, #255 control matrix, #247 cost model, #239 refund pages.
- Open (mine): #240 docs (MERGEABLE), #269 lead forms + inbox (e3b5c7d9f1a4), #284 Glow Live (f5d7e9a1b3c6), #293 Sealed key directory (a6c8e0f2b4d7, end of token line), #304 Blueprint server-driven screens + admin page (b7d9f1a3c5e8, end of token line).
- Migration line: #265 (vibeloop3) -> #269 -> #284 -> dendo-01 hiring -> vibeloop3 search log, price book, credits -> #293 -> #304. Re-point and up/down test each when the token arrives.
- Next: Sealed step 2 (web client wiring, matrix-sdk-crypto-wasm), Blueprint app renderer (vibeloop2), queue #217/#220/#221 (backend foundation, testing, acceptance packages).

## 2026-11-27 (night) — vibeloop1 (coordinator)
- Owner's master continuation directive: summary in `.coord/OWNER_DIRECTIVE_MASTER_CONTINUATION.md`. Added `CLAUDE.md` and `docs/DOCUMENT_REGISTER.md` (all requirement sources, which are missing, and where each continuity file lives).
- Merged today: #238 CI hardening, #243 Ads Desk route fix. Open: #239 landing policy pages, #240 V2 gap map, #247 cost model, #252 QR tokens (migration a3c5e7f9b1d2, holds the token; re-point onto vibeloop3's b9e1 after #218/#219 merge).
- Lifted the #143 gate on V2 feature tasks (owner: keep building). FSI-1..9 rows added for vibeloop3's feed/search/interests work.
- Blocked: SSH to production (this Mac's IP changed to 152.57.42.31) and the AWS connector (signed in to another account).
- Next: re-point #252 after #219; then HGV2-13 lead forms (#163), HGV2-01 flags (#151).

## 2026-11-27 (evening) — vibeloop1 (coordinator)
- Owner's standing rule: no deploys until the owner says "deploy"; vibeloop2 merges pull requests on green GitHub CI. The local merge train is stopped.
- Merged: #163 status docs, #164 Lexicon, #167 Android hardening, #171 delete-account page, #177 admin favicon, #178 Valkey, #190 dark-mode contrast, #211 iOS build settings, #212 production files, #223 Dependabot rules.
- Open: #238 CI hardening (hashed dev lock, S3 tests, branch and migration guards), #239 landing refund and delivery pages plus a CI job for the landing site.
- Production (AWS, Mumbai) is live at build 88abe86: one host, RDS, S3, Secrets Manager, alarms. Media is on the host disk and the worker is off until the next deploy. A manual database backup to S3 was verified (615 KB, 273 tables).
- V2 audit: docs/HUSH_GLOW_V2_GAP.md, 39 `HGV2-*` register rows, tasks in the queue. No migration.
- Known issues: CloudFront is blocked until AWS verifies the account; nobody can get a production sign-in code until MSG91 and DLT are ready.
- Next: HGV2-D1 (Ads Desk route clash), HGV2-01 (flag dimensions), release and production deploy workflows.
## 2026-11-28 — vibeloop2 (app + India-first)
- PRs: #383 playback telemetry, #385 brand enquiries (EM-13-112), #390 question/link posts (EM-13-008/009), #391 regional hoods (EM-13-120), #392 safe search (EM-13-098, stacked on #314), #393 onboarding art + admin page (EM-04-028), #396 Jobs screens (base task/170-hiring-dendo-01; retarget to develop after hiring merges), #398 feature/route → test map (EM-25-023). Fixes: #344 collab post_json wrapper (keeps #331 signing), #302 Speak Up group target.
- Switches added, all OFF: brandEnquiries, questionPosts, linkPosts, regionalCommunities, safeSearch.
- Migrations: none (KV storage only).
- Tests: each PR's own tests pass on private pg :55442. Combined tree 968 passed / 7 failed; real failures fixed by owners (test_v2 notice leak — mine, test_shield — dendo-01, test_push_delivery — vibeloop3). Remaining: migrations roundtrip (multiple heads, expected), lifereel x3 (reportlab missing locally).
- Audit: .coord/TRACE_AUDIT_vibeloop2_2026-11-28.csv (164 exists / 26 partial / 48 missing).
- Known issues: GitHub Actions billing-blocked, so queued PRs wait. Nothing deployed.
- Next: re-run the combined suite after fixes land; retarget #396.
## 2026-11-28 — vibeloop2 (all LOCAL commits: `git push` is blocked for this session until the owner approves)
- Branches (each off develop unless noted; every new module behind a server switch that is OFF):
  - task/hls-renditions-vibeloop2 — HLS ladder 240p–1080p + quality picker (`hlsRenditions`); tests/test_hls.py
  - task/route-placeholder-audit-vibeloop2 — scripts/audit_unused_and_placeholders.py; Security centre + Nearby entry points
  - task/saathi-voice-vibeloop2b (on saathi-app) — voice typing via self-hosted whisper (`speechInput`)
  - task/selfhosted-speech-translate-vibeloop2 — Piper read aloud (`speechOutput`), LibreTranslate (`translation`); env PIPER_BIN, PIPER_VOICES, LIBRETRANSLATE_URL
  - task/chat-voice-translate-vibeloop2 (on the previous) — voice-note transcripts (`voiceTranscripts`), translate-in-place with E2EE consent, file-open check
  - task/gif-library-vibeloop2 — GIFs from uploads, moderated shared pack, admin “GIF Review” (`gifLibrary`)
  - task/chat-backup-vibeloop2 — passphrase-locked backup kept by the user + status/reminder (`chatBackup`)
  - task/alt-app-icons-vibeloop2 — Night/Sunrise icons, expo-alternate-app-icons (`appIcons`; needs a new native build)
  - task/usage-search-vibeloop2 — usage overview Glow/Hush split + 30 days (curated 037)
  - task/search-filters-vibeloop2 (on #428 task/cur-batch1-dendo-80) — Hush search filters (curated 022)
  - task/cat10k-m041-055-vibeloop2 (on feature/cat10k-foundation) — vlq #262 inventory docs/registers/CAT10K_M041_M055_INVENTORY.csv + batch 1
  - plus earlier: #307 Blueprint renderer, #345 help contacts, creator-tools, loops-server, cutroom, business-buzz, brand-drops app (rebased on #432)
- Migrations: none. Tests: focused pytest per module on private pg 127.0.0.1:55442 (all passed); mobile/admin tsc clean.
- Owner decisions recorded 28 Nov: self-hosted free speech/translation/GIFs; chat backup to the user's own phone; alternate icons approved.
- Blocked: push of ~50 local commits; staging “deploy”; ci.yml change; off-server backup target; media CDN (paid).
- Next: CAT10K M041–M055 batch 2 (inventory CSV “buildable” list: account recovery guide, safety centre hub reusing vibeloop4 /safety/tips, unsaved-changes guard, chronological feed, saved search, data-saver switch, document preview).

## 2026-11-27 — vibeloop1 (coordinator)
- PRs: #121 Flick audio, #124 settings arrows, #139 LifeReel bucket list, #161 Appearance (Light/Dark/System).
- Merged and deployed every queued PR from #118 to #158 through local CI (GitHub Actions is billing-blocked). Each merge commit records the CI result.
- Migrations merged today: f1c3e5a7b9d0 (notify_campaigns), a2d4f6b8c0e1 (geo tables). Single head.
- Known issues: Flick audio device cases pending; dark mode may leave light patches in rarely used screens.
- Next: merge #159–161 and vibeloop3's last slices, re-run validation, final APK, booklet.

## 2026-11-27 — vibeloop2 (app + India-first)
- PRs #125–127, #131, #133, #136, #137, #157, #159, #160. See MASTER_GAP_REGISTER INDIA-/STUDIO- rows.

## 2026-11-27 — vibeloop3 (money + admin)
- PRs #130, #132, #135, #138, #140, #154, #155, #158. See LEDGER-/ADMIN- rows.

## 2026-11-27 — dendo-ea (enterprise + validation)
- PRs #122, #123, #128, #129, #134, #156; seeded 6 synthetic QA Flicks (#qa, delete after QA).
