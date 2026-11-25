# 04 · Risk register

Status as of 26 Nov 2026, develop @ cd99712. Each risk links to its evidence (code, doc or vlq task). Likelihood and impact
are judgements (H/M/L) made for a staging-only app heading to its first real users; re-score them before production.
Owners are suggestions: vibeloop1 = infra/CI/ops, vibeloop2 = app/admin UI, vibeloop3 = money/ledger/ads,
dendo-ea = compliance/security docs, **Owner** = the business owner (accounts, keys, legal, people).

| # | Risk | Area | L | I | Evidence | Mitigation / status | Owner |
|---|---|---|---|---|---|---|---|
| R-01 | Real users can't sign in: OTP SMS/email not live | Product | H | H | MSG91 + DLT not set up; staging shows demo codes | Provide MSG91 + DLT, then Admin → Plugs. BLOCKED_EXTERNAL | Owner |
| R-02 | Calls fail on mobile data | Product | H | H | TURN relay deployed, AWS ports closed (booklet 25 Nov) | Open UDP/TCP 3478 + UDP 49160–49200. BLOCKED_EXTERNAL | Owner |
| R-03 | Money can't move for real: refunds, payouts, ad billing | Money | H | H | Sandbox money (PR #61); provider keys missing | Razorpay/Cashfree (+ Payouts) test keys, then an end-to-end test on staging | Owner, vibeloop3 |
| R-04 | Data loss: database backups and media on the same EC2 volume | Ops | M | H | RUNBOOK §4 "Gaps"; no S3 | S3 off-box copies + volume snapshots once AWS access returns (vlq #36). Restore drill passed 26 Nov | Owner, vibeloop1 |
| R-05 | Chat encryption is over-trusted (no forward secrecy, server key swap possible, 1:1 text only) | Security | M | H | doc 19 T1–T4 | Honest wording now; Sealed upgrade (vlq #54); external review before marketing claims | vibeloop1 |
| R-06 | Child sexual abuse material reaches the platform | Safety / legal | M | H | doc 22 §5: no hash-matching provider, scanner not connected, `safety.scanUploads` off | Connect a CSAM hash provider and scanner; turn on upload holds; counsel on reporting duty | Owner, vibeloop1 |
| R-07 | Legal non-compliance at launch (IT Rules grievance officer, DPDP notice/consent, CERT-In logs) | Legal | M | H | COMPLIANCE.md (PR #70/#80); Grievance Officer page not published; 180-day logs not configured | Publish the Grievance Officer page; counsel review; log retention (vlq #93) | Owner, dendo-ea |
| R-08 | Teens' data processed without guardian consent | Legal | M | M | DPDP s9 flow in PR #80, switch off by default | Decide on and switch on `safety.parentalConsent`; mobile screens (vlq #107) | Owner, vibeloop2 |
| R-09 | Staff account takeover reaches every user's data | Security | L | H | 2FA optional for staff (doc 26 F3) | Make 2FA mandatory for staff roles | vibeloop1 |
| R-10 | Photos leak home location (EXIF/GPS) | Privacy | M | M | doc 26 F4: no stripping code | Strip metadata on upload | vibeloop1 / vibeloop2 |
| R-11 | Account erasure leaves analytics and security rows behind | Privacy / legal | H | M | doc 26 F1: purge keeps the user row; `active_days`, `post_views`, `usage_days`, `search_history`, `security_events`, `status_views`, `wellbeing_prefs` not purged | Add them to `PURGE_DELETE`; audit the add-on tables; add them to the export | backend (to assign) |
| R-12 | Users expect their language but get English | Product | H | M | doc 25: 4 of 8 offered languages have 0 strings; most screens are hard-coded English | Move text to `t()` keys; translate; or offer only en/hi/ta/te until done | vibeloop2 |
| R-13 | App unusable with a screen reader or large fonts | Product / legal | M | M | doc 25 §2 | vlq #96 accessibility pass | vibeloop2 |
| R-14 | Nobody notices an outage at night | Ops | M | H | doc 27: alerts in the admin only, no paging; on-call UNKNOWN | Wire alert delivery (email/SMS/Slack); name an on-call rota | Owner, vibeloop1 |
| R-15 | CI is down (GitHub Actions billing), so a bad merge ships | Engineering | M | M | Since about 19:39Z 25 Nov; checks run by hand (deploy/staging/README.md §1) | Restore billing; until then vibeloop1 runs ci.yml locally before each merge | Owner |
| R-16 | Single EC2 host: one failure takes everything down | Ops | M | H | Staging is one Docker Compose host; production not built (vlq #4) | Production plan in SCALING.md §4 (RDS, multiple API nodes) before launch | vibeloop1 |
| R-17 | Spam and bot sign-ups | Safety | M | M | No CAPTCHA or bot detection (doc 26) | New-account limits exist; add CAPTCHA / device checks before public launch | vibeloop1 |
| R-18 | Demo screens and demo data mislead testers or users | Product | M | L | "not ready" panels (Editor export, Copilot AI, Live) behind `showNotReady`; demo money labelled | Keep `showNotReady` off in prod; demo-data clear before launch (PR #61) | vibeloop2 |
| R-19 | Many parallel sessions edit the same files, causing merge breakage | Engineering | M | M | 4 Claude sessions; vlq locks + merge trains | Keep vlq discipline; one merger (vibeloop1) | All |
| R-20 | Play Store rejection (UGC rules, account-deletion URL, Data safety form) | Release | M | M | doc 26 §4: web deletion URL UNKNOWN | Add a web deletion page; fill the Data safety form | Owner, vibeloop1 |
| R-21 | Firebase API key misuse | Security | L | M | SECURITY_SCAN.md: key public by design, not yet restricted | Restrict it to the package name and signing SHA in Google Cloud Console | Owner |
| R-22 | Settings tampering by users (lifting own restriction) | Security | — | — | SEC-1 found 26 Nov | Fixed in PR #76: close the risk once merged and deployed | vibeloop1 |
| R-23 | Market risk: incumbents (Instagram, WhatsApp, ShareChat) out-spend a new app | Business | H | H | Booklet 26 Nov (market section) | Regional-first launch, unique features, Dendo cross-promotion | Owner |

## Review

- Re-score this table before each staging release and before production.
- Close a risk only with evidence: a merged PR, a staging check, or the owner's confirmation.
