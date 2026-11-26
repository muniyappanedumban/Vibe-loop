# 05 · Implementation roadmap (staging → production)

Status as of 26 Nov 2026, develop @ c8b5174. An ordered path from today's staging build to a first production release.
Derived from the open vlq tasks (`vlq list --all`), [31_DECISIONS_ASSUMPTIONS_BLOCKERS.md](31_DECISIONS_ASSUMPTIONS_BLOCKERS.md),
[29_RELEASE_ACCEPTANCE_CHECKLIST.md](29_RELEASE_ACCEPTANCE_CHECKLIST.md), [04_RISK_REGISTER.md](04_RISK_REGISTER.md) and
[PRODUCTION_KEYS.md](PRODUCTION_KEYS.md). Gaps are detailed in [01_FEATURE_GAP_REGISTER.md](01_FEATURE_GAP_REGISTER.md).
No dates are given: none are recorded in those sources. Production, app stores and real money stay out of scope until
the owner authorises them (31, decision of 25 Nov).

## A. Blocked on the owner (accounts, keys, AWS)

Engineering can't finish these. Order follows PRODUCTION_KEYS.md §5 and the P0 list in doc 29.

| Order | Item | Unblocks | Source |
|---|---|---|---|
| A1 | Restore GitHub Actions billing | CI green on release commit, signed APK from CI (29 P0) | R-15, doc 28 |
| A2 | Open AWS ports: TURN UDP/TCP 3478 + UDP 49160–49200; SFU UDP 50000–60000 + TCP 7881 if an SFU is wanted | Calls on mobile data; SFU for Live (#97) | R-02, vlq #67 notes |
| A3 | MSG91 + DLT (entity, header, OTP template), or accept email-only sign-in | Real sign-in | R-01, 29 P0 |
| A4 | Razorpay or Cashfree merchant + RazorpayX / Cashfree Payouts, test keys first | Pay → refund → payout end to end on staging; settlement fetch (#121) | R-03, PRODUCTION_KEYS §1 #3–4, §3 |
| A5 | Google Maps / Places key | Place search, map previews, Orbit | doc 18 |
| A6 | Public domain + DNS + Search Console / Bing | Public site indexing (`SITE_INDEX=1`, `SITE_URL`) | 29 P1, vlq #116 |
| A7 | AWS IAM for S3 (+ CloudFront) | Off-site backups, media off the EC2 disk | R-04, 29 P0 |
| A8 | CSAM hash provider + scanner plug | `safety.scanUploads` on | R-06 |
| A9 | Legal review (DPDP, IT Rules grievance officer, ads/consumer, GST); publish Grievance Officer page | Legal launch | 29 P0, R-07, COMPLIANCE.md |
| A10 | Independent security / crypto review | Any public "end-to-end encrypted" claim | 29 P0, doc 19 |
| A11 | Decisions: staff 2FA mandatory in prod; `safety.parentalConsent` on; Orbit/Nearby privacy sign-off | 29 P0/P1, R-08, R-09 | 29, 04 |
| A12 | Alert paging channel (email/SMS/Slack) + named on-call | 29 P0, R-14 | 29, 27 |
| A13 | Production AWS stack approval (vlq #4), Play Console, Firebase prod project, keystore; Apple accounts for iOS (#42) | Production + store release | PRODUCTION_KEYS §1, §4 |
| A14 | Restrict the Firebase API key to package + signing SHA | R-21 | SECURITY_SCAN.md |

## B. Engineering, in order

### Phase 1 — finish and merge in-flight work (staging)
1. Merge or close open PRs not on develop at c8b5174: #69, #71, #73, #74, #75, #77, #79, #83, #84, #86, #87, #88, #92
   (list from `git log --merges`; per-PR status in [02](02_PR_TASK_RECONCILIATION.md)).
2. In-progress tasks: #66 audio player, #115 Spark Boost, #121 settlement fetch, #34 onboarding v2 mobile, #37 Earn
   screens, #112 ad measurement (#71 is its duplicate), #118 shopping tags, #75 parity umbrella, #122 these docs.
3. P1 open product tasks: #82 chat completeness, #85 navigation remodel, #81 media picker, #80 Approvals inbox,
   #86 KYC UI, #74 in-app ads, #73 Ads Manager, #102 LifeReel UI, #103 motion, #90 maker credit.

### Phase 2 — release hardening (needed for 29 P0/P1 lines engineering owns)
4. Accessibility pass (#96, after #85); localisation decision for languages with no strings (R-12, no task found).
5. Mobile guardian consent, nominee, grievance row (#107) so the A11 consent switch has UI.
6. Profile completeness (#83).
7. Wire alert delivery once A12 is decided (R-14; no task found).
8. CAPTCHA / device checks for sign-up (R-17; no task found).
9. Web account-deletion page + Play Data safety form (R-20; status UNKNOWN).
10. Add-on tables erasure audit (R-11 remainder).
11. Final screen-by-screen capture vs baseline; real Android phone smoke on Wi-Fi and mobile data (29 P1; needs A2).
12. End-to-end money run on staging in test mode (pay → refund → payout) once A4 lands (PRODUCTION_KEYS §3).

### Phase 3 — production build-out (vlq #4, after A1, A7, A13)
13. Production stack per [SCALING.md §4](SCALING.md): separate DB (RDS), ≥ 4 vCPU API nodes, Redis managed,
    S3 + CloudFront media, off-site backups and a tested restore.
14. Set production env from PRODUCTION_KEYS §2 (`ENV=production`; the config guard refuses `SANDBOX_MONEY=1`,
    `config.py`); rotate every secret; `DEMO_OTP` unset; run migrations; first owner admin with 2FA.
15. Re-run k6 against production sizing; publish SLOs (SCALING §2b is staging-only).
16. Go-live sequence in PRODUCTION_KEYS §5: MSG91 live → demo data cleared → ₹1 live payment/refund/payout →
    Grievance Officer page → S3/backups/alerts → signed APK → Play internal → closed → production.
17. Watch 60 minutes after deploy; roll back on any high alert or 5xx above 2 % (29 Go/no-go,
    [30_DEPLOYMENT_ROLLBACK_PLAN.md](30_DEPLOYMENT_ROLLBACK_PLAN.md)).

### Phase 4 — after first release (p2/p3 tasks)
| Task | What | Depends on |
|---|---|---|
| #42 | iOS release pipeline (PR #29 open) | Apple accounts (A13) |
| #54 | Hush E2EE upgrade (Sealed) | external review (A10) before marketing |
| #97 | Glow Live on an SFU | SFU ports (A2), #67 |
| #98 | Auto captions + AR lenses | render worker |
| #49 | Multi-clip editor | render worker |
| #119 | Notes bubble | #85 |

## Not in this roadmap

- Market and business risks (R-23) are the owner's.
- Dates, team size and capacity targets: not recorded in any source doc (UNKNOWN).
