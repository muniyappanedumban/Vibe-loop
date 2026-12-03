# Production readiness gates

Status as of 27 Nov 2026, develop @ 0fdd767. **G4 and G7 were updated at e9367c8** (vibeloop1): iOS is in scope and the production environment now exists.

This page holds the gates G0–G9, exactly as the owner named them. **No gate passes automatically.** A gate passes only
when its evidence is linked here and its approver has signed the row (name, date, and a link to the evidence). Gates are
signed in order: G8 (the owner's authorisation) can't be signed while any earlier gate is open.

**Status words** (same as [ENTERPRISE_COMPLETENESS_AUDIT.md](ENTERPRISE_COMPLETENESS_AUDIT.md)):
- **VERIFIED COMPLETE**: proven by a cited test or a recorded staging run.
- **PARTIALLY COMPLETE**: some of the evidence exists.
- **MISSING**: no evidence.
- **BROKEN**: built but wrong.
- **NOT APPLICABLE**: out of scope for this release.
- **BLOCKED**: waiting on something external, which is named.

**Gate decision:** each gate is **OPEN** until it is signed. Today **none is signed**.

**Related:**
- Area detail: [ENTERPRISE_COMPLETENESS_AUDIT.md](ENTERPRISE_COMPLETENESS_AUDIT.md)
- Security and privacy findings: [SECURITY_PRIVACY_FINDINGS.md](SECURITY_PRIVACY_FINDINGS.md) (written in parallel)
- Checklist: [29_RELEASE_ACCEPTANCE_CHECKLIST.md](29_RELEASE_ACCEPTANCE_CHECKLIST.md)
- Deploy plan: [30_DEPLOYMENT_ROLLBACK_PLAN.md](30_DEPLOYMENT_ROLLBACK_PLAN.md)
- Staging evidence: [RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md)
- Owner blockers: [31_DECISIONS_ASSUMPTIONS_BLOCKERS.md](31_DECISIONS_ASSUMPTIONS_BLOCKERS.md), [01_FEATURE_GAP_REGISTER.md](01_FEATURE_GAP_REGISTER.md) B-01..B-13

**Consistency check:** `docs/MASTER_EXECUTION_STATUS.md` **doesn't exist** at this sha, so it couldn't be compared. These gates were checked against doc 29, doc 30, doc 31 and RELEASE_ACCEPTANCE_EVIDENCE; the disagreements are listed at the end. Nothing here was checked against live staging or GitHub. It is read from the repo and from recorded runs.

## Summary

| Gate | Name | Status | Approver | Signed |
|---|---|---|---|---|
| G0 | Repository audit and baseline complete | PARTIALLY COMPLETE | Owner (dendo-ea prepares) | — |
| G1 | P0/S0 issues resolved, core user journeys pass | PARTIALLY COMPLETE | dendo-ea (validation) + Owner | — |
| G2 | All launch-scope PRs merged and staging deployed | PARTIALLY COMPLETE | vibeloop1 (merge/deploy) + Owner (scope) | — |
| G3 | Android real-device acceptance passed | MISSING | Owner (named human tester) + vibeloop2 | — |
| G4 | iOS acceptance passed, if iOS is in this release | MISSING (build settings merged, TestFlight build on hold) | Owner + vibeloop1 (build) + vibeloop2 (acceptance) | — |
| G5 | Web/admin acceptance passed | PARTIALLY COMPLETE | vibeloop2 + Owner | — |
| G6 | Security, privacy, legal and payment reviews signed off | MISSING | Owner + counsel + independent security reviewer; payments: vibeloop3 + Owner | — |
| G7 | Production infrastructure, backup/restore, monitoring and rollback verified | PARTIALLY COMPLETE (environment live; drills not run) | vibeloop1 + Owner | — |
| G8 | Owner authorises production rollout | MISSING | **Owner only** | — |
| G9 | Staged rollout monitored, rollback criteria and incident owner active | MISSING | Owner (release owner) + named on-call incident owner | — |

Counts: VERIFIED COMPLETE 0 · PARTIALLY COMPLETE 4 · MISSING 4 · BROKEN 0 · NOT APPLICABLE 1 · BLOCKED 1.

## G0. Repository audit and baseline complete

- **Status:** PARTIALLY COMPLETE
- **Evidence present:**
  - Docs 00–31 and the enterprise docs: [IDENTITY_AND_ACCOUNT_LIFECYCLE.md](IDENTITY_AND_ACCOUNT_LIFECYCLE.md), [RELIABILITY_AND_DISASTER_RECOVERY.md](RELIABILITY_AND_DISASTER_RECOVERY.md), [DATA_GOVERNANCE_REGISTER.md](DATA_GOVERNANCE_REGISTER.md), [SUPPLY_CHAIN_SECURITY_AUDIT.md](SUPPLY_CHAIN_SECURITY_AUDIT.md) and this audit.
  - Registers: [ENTERPRISE_RISK_REGISTER.csv](ENTERPRISE_RISK_REGISTER.csv), [MASTER_GAP_REGISTER.csv](MASTER_GAP_REGISTER.csv), `docs/registers/*.csv`.
  - Generated API contract: [13_API_CONTRACTS.md](13_API_CONTRACTS.md) and `docs/api/openapi.json`.
  - SBOMs: `docs/sbom/`.
  - Visual baseline of 349 screen captures, `evidence/baseline/2026-11-26_8c315ae` (git-ignored, [OWNER_REQUESTS_TRACKER.md](OWNER_REQUESTS_TRACKER.md) #23).
- **What's missing:**
  - Several baseline docs are out of date with the code. [ENTERPRISE_COMPLETENESS_AUDIT.md §0](ENTERPRISE_COMPLETENESS_AUDIT.md) lists 11 corrections: erasure, recovery, Python lock, backups, HSTS, EXIF, retention, languages, and the `ENV` value among them.
  - The risk register rows R-ENT-01, R-ENT-10, R-ENT-11, R-11 and R-22 need re-scoring against current code.
  - `MASTER_EXECUTION_STATUS.md` is absent.
  - The final screen capture against the baseline hasn't been taken ([29 P1](29_RELEASE_ACCEPTANCE_CHECKLIST.md)).
- **Approver:** Owner signs; dendo-ea prepares.
- **Blocking items:**
  1. Apply the §0 corrections to the source docs and re-score the risk register.
  2. Take the final capture against the baseline (vibeloop1/vibeloop2).
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G1. P0/S0 issues resolved, core user journeys pass

- **Status:** PARTIALLY COMPLETE
- **Evidence present** (recorded runs):
  - API journeys on staging @ 84f0eaf (`scripts/smoke_staging.py`): **13/13 PASS**. Covers health, sign-in (user and staff), feed, post + comment + react, 1:1 chat, upload with EXIF strip, push token, LifeReel, places, orbit, admin vitals, ads slot and boosts quote ([RELEASE_ACCEPTANCE_EVIDENCE.md §1](RELEASE_ACCEPTANCE_EVIDENCE.md)).
  - Admin RBAC sweep: **146 GET routes, 0 failures** (§3).
  - INR/IST locale sweep: **14/14** (§2).
  - Flick audio QA: A1 ffprobe on staging PASS (`RELIABILITY_AND_DISASTER_RECOVERY.md`); A2–A5 PASS on emulator build 153 (vibeloop2, 27 Nov). A6 (speaker/headset/Bluetooth) needs a real phone (G3).
  - Flick audio QA **A1 PASS** ([RELIABILITY_AND_DISASTER_RECOVERY.md](RELIABILITY_AND_DISASTER_RECOVERY.md), "QA case A1").
  - Local CI on the `0fdd767` train: **600 passed, 2 skipped**, plus the admin build and mobile `tsc` (merge commit body).
  - Security regression suite: `test_admin_authz.py`, `test_sec1_settings.py`, `test_media_privacy.py`, `test_hardening.py` ([28](28_TEST_STRATEGY_AND_RESULTS.md)).
- **What's missing:**
  - **Open S0/P0 items:**
    - Off-box backups: BLOCKED (R-ENT-02).
    - Real OTP delivery: BLOCKED (R-01).
    - No CSAM hash provider: MISSING (R-06).
    - No paging or on-call: MISSING (R-14).
    - Staff MFA is not enforced (R-09).
    - Where the secrets are backed up is unknown (R-ENT-05).
    - No web deletion URL (R-20).
  - **Journeys not yet proven:**
    - Flick audio **A2–A5** are in progress with vibeloop2 ([REEL_AUDIO_ROOT_CAUSE.md](REEL_AUDIO_ROOT_CAUSE.md): NOT RUN in the repo).
    - Sign-in has only been exercised with `DEMO_OTP` (staging `deploy/staging/docker-compose.yml` `ENV: dev`, `DEMO_OTP: "1"`).
    - Calls on mobile data are BLOCKED by the TURN ports (R-02).
    - Real-money pay → refund → payout is BLOCKED by provider keys (R-03).
    - The RBAC sweep covered GET routes only. Write routes and the role-by-role matrix weren't swept, because staging has no moderator or finance demo accounts.
- **Approver:** dendo-ea (validation evidence) and Owner (accepts any residual S0/P0 risk in writing).
- **Blocking items:**
  1. Close or formally accept every S0/P0 row in the [audit](ENTERPRISE_COMPLETENESS_AUDIT.md) and in R-01, R-06, R-09, R-14, R-20 and R-ENT-02.
  2. Record A2–A5 results.
  3. Re-run `smoke_staging.py` with real OTP once MSG91 is live.
  4. Add moderator and finance staging accounts and run a write-route RBAC sweep.
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G2. All launch-scope PRs merged and staging deployed

- **Status:** PARTIALLY COMPLETE
- **Evidence present:**
  - develop is @ `0fdd767` and passed local CI (see G1).
  - The last recorded staging deploy is **@ 84f0eaf** ([RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md), header).
  - Staging is deployed with the SSH fallback ([deploy/staging/README.md](../deploy/staging/README.md), [30](30_DEPLOYMENT_ROLLBACK_PLAN.md)).
- **What's missing:**
  - **No launch scope is defined.** No doc lists which PRs or features are in scope for the first production release.
  - **5 merges on develop after 84f0eaf** have no deploy recorded:
    - #154 notification campaigns
    - #155 grievance desk
    - #156 validation docs/scripts
    - #157 route-param guards
    - #158 India geo DB, which includes migration `a2d4f6b8c0e1`
  - The open-PR list can't be checked from the repo, so it is UNKNOWN. This audit didn't contact GitHub.
  - The newest signed APK is from `906e924` (RELEASE_ACCEPTANCE §5), older than both 84f0eaf and develop.
- **Approver:** vibeloop1 (merge trains and deploy) and Owner (signs the launch-scope list).
- **Blocking items:**
  1. The owner approves a launch-scope list (PRs and features in, features off by flag).
  2. Merge the in-scope PRs.
  3. Deploy develop to staging, recording the deployed sha and `/health/ready`.
  4. Build the APK from that sha.
  5. GitHub Actions billing (R-15) is still BLOCKED, so CI and APK runs remain manual until then.
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G3. Android real-device acceptance passed

- **Status:** MISSING
- **Evidence present:**
  - Emulator only: the staging APK smoke on the Android 15 emulator on 26 Nov covered install, launch, sign-in, Glow, Hush and push (doc 28 results; `evidence/staging-apk/*/SMOKE.md`, git-ignored).
- **What's missing:**
  - **No real-device acceptance is recorded.** The [29 P1](29_RELEASE_ACCEPTANCE_CHECKLIST.md) line "Staging APK smoke on a real Android phone … Wi-Fi and mobile data" is unticked.
  - The APK under test is stale (G2).
  - Calls on mobile data can't pass until the TURN ports are open (R-02).
  - No accessibility walk-through with TalkBack (vlq #96, R-13).
  - No test on a low-end device or for Indic font rendering (doc 25).
- **Approver:** Owner (or a named human tester with a physical device) plus vibeloop2 (fixes).
- **Blocking items:**
  1. Build the APK from the G2 sha.
  2. Run the acceptance script on at least 2 physical devices. PROPOSED: one low-end and one recent Android, each on Wi-Fi and Indian mobile data. Cover the G1 journeys, Flick audio A1–A5, push, calls and account deletion, and record the results.
  3. Open the AWS TURN ports (Owner).
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G4. iOS acceptance passed, if iOS is in this release

- **Status:** MISSING. iOS is in scope since 27 Nov: the owner supplied the Apple Developer account and App Store Connect app.
- **Evidence present:**
  - Build settings merged in #211: `mobile/eas.json` (staging and production profiles), bundle id `app.vibeloop.mobile`, Face ID usage text, `deploy/ios/build-testflight.sh`, [IOS_RELEASE.md](IOS_RELEASE.md).
  - Readiness review: [IOS_READINESS_AND_ACCEPTANCE.md](IOS_READINESS_AND_ACCEPTANCE.md).
- **What's missing:** a TestFlight build (on hold until the owner says go), the Apple export-compliance (encryption) answer, and an acceptance run on a real iPhone equal to G3.
- **Approver:** Owner.
- **Blocking items:** the owner's go-ahead for the TestFlight build; a named tester with an iPhone.
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G5. Web/admin acceptance passed

- **Status:** PARTIALLY COMPLETE
- **Evidence present:**
  - Crawl of the deployed web app `/app/`: **137 screens opened, 131 clean.** The 6 flags were analysed: crawler artefacts plus one CORS blip during a restart that was clean on re-crawl. **No real broken buttons** ([RELEASE_ACCEPTANCE_EVIDENCE.md §4](RELEASE_ACCEPTANCE_EVIDENCE.md)).
  - The suggested guards for 5 screens that open without their route parameter were merged in #157, after the crawl.
  - Admin RBAC sweep: 146 GET routes, 0 failures (§3). `test_admin_authz.py` checks every admin operation.
  - Admin `tsc -b && vite build` passes in local CI.
  - Hosted web app sign-in + Glow home at 390 px (doc 28).
  - **Browser matrix, 27 Nov ([WEB_ACCEPTANCE.md](WEB_ACCEPTANCE.md)):** Firefox 130/137, WebKit (Safari engine) 129/137 and Chrome at 320 px 130/137 clean. Every flag was analysed: expected states, crawler artefacts or one copy bug, with **no engine-specific failures**. This run also re-crawled `/app/` after #157, and the PostDetail, BlinkChain, WatchParty and BlinkStickersEdit flags are gone. Edge is covered by the Chromium engine.
- **What's missing:**
  - Layout overflow at 320 px isn't measured, and real Safari on iOS isn't tested (G3/G4).
  - Copy bug: Business billing/leads say "arrive with the next server update" when the user has no business account (vibeloop2).
  - Admin **write** flows haven't been through acceptance. That includes the four-eyes flows for campaigns and approvals and the Approvals tabs fix from LEDGER-11, where a screenshot is still owed.
  - No role-by-role admin check (owner account only).
  - The final admin visual review against the baseline is owed (29 P1).
  - Accessibility (keyboard, aria) hasn't been audited (doc 25).
  - The public site needs a domain, `SITE_INDEX=1` and Search Console setup (B-07, 29 P1).
- **Approver:** vibeloop2 (web/admin) and Owner.
- **Blocking items:**
  1. Re-crawl `/app/` at the final G2 sha (done at the 27 Nov sha; repeat on the release build).
  2. Write an admin write-flow acceptance script and run it as owner, moderator, support and finance test accounts.
  3. Get a public domain (Owner).
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G6. Security, privacy, legal and payment reviews signed off

- **Status:** MISSING. No review has been signed off.
- **Evidence present** (internal material for the reviewers):
  - [SECURITY_PRIVACY_FINDINGS.md](SECURITY_PRIVACY_FINDINGS.md) (in progress)
  - [26_SECURITY_PRIVACY_COMPLIANCE.md](26_SECURITY_PRIVACY_COMPLIANCE.md), [COMPLIANCE.md](COMPLIANCE.md) (IT Rules, DPDP and CERT-In map) and [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md)
  - [19_HUSH_ENCRYPTION_THREAT_MODEL.md](19_HUSH_ENCRYPTION_THREAT_MODEL.md)
  - [SUPPLY_CHAIN_SECURITY_AUDIT.md](SUPPLY_CHAIN_SECURITY_AUDIT.md) (scan on 27 Nov)
  - The ledger audit (MASTER_GAP_REGISTER LEDGER-1..15)
  - Tests for erasure, export, consent and grievance (see audit areas 1, 3, 4 and 8)
- **What's missing:**
  - Counsel review of DPDP, IT Rules 2021, consumer/ads rules and GST (29 P0 "Legal review").
  - An independent security review or penetration test (doc 26 §1 MISSING).
  - An independent crypto review before any end-to-end encryption claim (29 P0, R-05).
  - Payments review: live keys plus one real ₹1 pay → refund → payout run by the owner (PRODUCTION_KEYS §5 step 4), which is BLOCKED on provider accounts (R-03).
  - A CA review of GST and the TDS position (audit 8.3).
  - Grievance officer page not published (COMPLIANCE).
  - No decision on `safety.parentalConsent` (R-08).
  - No CSAM hash provider or reporting path (R-06).
  - The Play Data safety form and web deletion URL (R-20).
  - Firebase key restriction (R-21).
- **Approver:** Owner + external counsel (legal and privacy); an independent reviewer (security and crypto); vibeloop3 + Owner (payments). Each review is signed separately.
- **Blocking items:**
  1. Engage counsel and a security reviewer (Owner).
  2. Provider accounts and keys (Owner).
  3. Close or accept the findings in SECURITY_PRIVACY_FINDINGS.md.
- **Sign-off:**
  - Legal ☐ ____
  - Privacy ☐ ____
  - Security ☐ ____
  - Payments ☐ ____

## G7. Production infrastructure, backup/restore, monitoring and rollback verified

- **Status:** PARTIALLY COMPLETE. The production environment was created on 27 Nov (AWS Mumbai, the owner's "Option A"). The drills below have not been run, so the gate stays open.
- **Evidence present:**
  - One host running the API, web, proxy, cache, TURN and backup containers from `deploy/production/docker-compose.yml`; a managed Postgres 16 database (encrypted, 7-day automated backups with point-in-time restore, deletion protection); media and backup buckets; application secrets in AWS Secrets Manager; an instance role with no keys on disk. All of it is created by `deploy/production/provision_aws.py` and described in `deploy/production/README.md`.
  - `https://api.vibeloop.dendoadd.in/health` answers `ok`; `/docs` answers 404; `ENV=prod`; demo OTP off (checked 27 Nov).
  - Database backup to S3 with a checksum: manual run on 27 Nov 13:23 UTC, 615,421 bytes, 273 tables listed by `pg_restore -l`. The first automatic dump (822 bytes) ran before the tables existed.
  - Five CloudWatch alarms that email the owner; the subscription is confirmed.
  - The prod config guard: `ENV=prod` refuses to start without secrets (`test_hardening.py::test_prod_refuses_to_start_without_secrets`, `test_production_config_guard`).
  - Staging restore drill on 26 Nov (RUNBOOK §4) and a local one on 27 Nov (RELIABILITY §6). Rollback steps and triggers ([30](30_DEPLOYMENT_ROLLBACK_PLAN.md)).
- **What's missing:**
  - Media on S3 and CloudFront. Media is on the host disk today through a temporary override. S3 needs the storage work in vlq #139; CloudFront needs AWS to verify the account (owner opens a support case).
  - The background worker. It is off until the next deploy, so scheduled jobs do not run in production yet.
  - A production restore drill, a rollback drill and an alert-delivery test, each recorded with times.
  - A production deploy workflow behind an approval step (`docs/process/GIT_AND_CICD.md` step 6). The first deploy was done by hand.
  - An external uptime probe and a named human on call (R-14). Alarms go to email only.
  - 180-day log retention in India (CERT-In).
  - Production RPO, RTO and SLOs (all PROPOSED).
  - SMS sign-in codes: MSG91 keys and DLT approval. Without them no member can sign in.
- **Approver:** vibeloop1 (builds and verifies) and Owner.
- **Blocking items:**
  1. Owner: say "deploy" for the next production build; AWS support case for CloudFront; MSG91 and DLT.
  2. vibeloop1: run and record the restore drill, the rollback drill and the alert-delivery test; write the deploy workflow.
- **Sign-off:** ☐ Name: ____ Date: ____ Evidence link: ____

## G8. Owner authorises production rollout

- **Status:** MISSING. No authorisation has been given. Doc 31's 25 Nov decision says production, app stores and real money stay out of scope until the owner authorises them.
- **Evidence present:** none. This is the owner's decision.
- **What's missing:** the owner's written go, recorded in doc 31 with the release sha. It needs G0–G7 signed first, or any accepted exception written down.
- **Approver:** **Owner only.**
- **Blocking items:** G0–G7.
- **Sign-off:** ☐ Owner: ____ Date: ____ Release sha: ____

## G9. Staged rollout monitored, rollback criteria and incident owner active

- **Status:** MISSING
- **Evidence present** (plan only):
  - Play staged rollout 5 % → 20 % → 100 % with a crash-rate gate ([30](30_DEPLOYMENT_ROLLBACK_PLAN.md) "Production").
  - A 60-minute watch after deploy, rolling back on any high alert or a 5xx rate above 2 % ([29](29_RELEASE_ACCEPTANCE_CHECKLIST.md) "Go / no-go").
  - Staging rollback triggers: `/health/ready` not green in 5 min, a high alert, 5xx > 2 % over 5 min, or a failed core smoke check (doc 30).
  - The client crash alert (`client_crashes`, ≥ 20 in 15 min).
- **What's missing:**
  - No Play Console production track (PRODUCTION_KEYS §1 #9).
  - No paging, so nobody is alerted during the rollout (R-14).
  - **No named incident owner or on-call.** Doc 29 names the rollback owner only as "on-call engineer", and doc 27 lists the on-call rota as UNKNOWN.
  - The crash-rate gate value for each stage isn't set (PROPOSED: halt if crash-free sessions fall below the previous stage's).
  - The rollback for app-config layers is manual (audit 10.4).
- **Approver:** Owner (release owner per doc 29) and the named on-call incident owner. Both must be active for the whole rollout window.
- **Blocking items:**
  1. A human on-call rota in INCIDENT_RESPONSE "Roles".
  2. Paging wired.
  3. Stage gates and hold times written into doc 30 (PROPOSED values marked).
  4. G8 signed.
- **Sign-off:** ☐ Release owner: ____ Incident owner: ____ Date: ____

## Top blockers (in order)

1. **Production drills not run** (G7): the environment exists since 27 Nov, but the restore drill, rollback drill and alert test are not recorded, media is not on S3 and the worker is off. vibeloop1, after the owner says "deploy".
2. ~~GitHub Actions billing~~ **resolved 27 Nov**: CI runs on every pull request and the three checks are required on `develop` and `main`.
3. **No off-box backups or secrets backup** (R-ENT-02, R-ENT-05): Owner → vibeloop1. This is S0 data-loss risk (G1, G7).
4. **No paging and no human on-call** (R-14): Owner + vibeloop1 (G1, G7, G9).
5. **No real-device Android acceptance** (29 P1). The APK is stale and the TURN ports are closed (R-02): Owner + vibeloop2 (G3).
6. **No external reviews**: legal, security/pentest, crypto, payments and CA (G6), plus missing provider accounts: MSG91 + DLT (R-01), Razorpay/Cashfree (R-03), and a CSAM provider (R-06).
7. **Launch scope undefined, and 5 merges not yet deployed to staging** (G2).
8. Flick audio **A2–A5** still in progress (vibeloop2) (G1).

## Disagreements with existing docs

- **MASTER_EXECUTION_STATUS.md:** absent, so there was nothing to reconcile. If it is added, its gate statuses should match this table or say why not.
- **[29_RELEASE_ACCEPTANCE_CHECKLIST.md](29_RELEASE_ACCEPTANCE_CHECKLIST.md) P0 "Backups nightly + pre-migration dumps + restore drill" is ticked.** That is true for **staging** only. For production the item is unproven (G7).
- **The other ticked P0 lines** (admin authz, SEC-1, EXIF) agree with the tests and the staging sweep (G1, G5).
- **[PRODUCTION_KEYS.md](PRODUCTION_KEYS.md) §2 `ENV` value:** see G7 blocking item 2.
- **[RELEASE_ACCEPTANCE_EVIDENCE.md](RELEASE_ACCEPTANCE_EVIDENCE.md) evidence is for 84f0eaf.** develop is 5 merges ahead, so the evidence doesn't yet cover #154–#158 (G2).
