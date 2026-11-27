# Hush + Glow V2: what exists, what is missing, who builds what

Owner of this document: vibeloop1 (coordinator). Written 27 November 2026.
Source: the owner's "Hush + Glow Master Implementation Specification V2.0" (27 November 2026), kept word for word in [`docs/specs/HUSH_GLOW_MASTER_V2.md`](specs/HUSH_GLOW_MASTER_V2.md). Part I of that file (sections 01 to 22) overrides its two appendices: Appendix A (the original master specification) and Appendix B (the original professional services and price lists).

This is an audit and a build plan. It is not evidence that anything in V2 is built. Rows marked EXISTING point at code and tests that are on `develop`. Nothing here is deployed by this document.

## 1. How the audit was done

- Baseline: `develop` at `0b8baa7`, re-checked at `e9367c8` after #231 (device sign-in) and #237 merged.
- Three read-only sweeps of `backend/app`, `backend/tests`, `mobile/src` and `admin/src`: identity, jobs and meetings; groups, QR, leads and files; ads, money, zones, admin and flags.
- I re-checked these findings by hand: the `/admin/campaigns` route clash, the store accepting `physical`, the view-once race, the missing archive checks, the Glow module gate, the device sign-in routes and the journal triggers.
- Two sweep findings were wrong and are **not** in this document: the journal tables do have database triggers that block UPDATE and DELETE (`migrations/versions/f3a7c1d5b9e2_journal.py`), and the finance overview does count gifts, memberships and ad top-ups (under their own kind names).
- Everything else is taken from the sweeps and carries a file path so the builder can confirm it before starting.

Status words:

| Word | Meaning |
|---|---|
| EXISTING | Built and tested on `develop`. Reuse it. |
| PARTIAL | Some of it is built. The row says what is missing. |
| MISSING | Nothing in the product code. |
| NEEDS DECISION | Cannot be built or switched on until the owner decides (section 7). |

## 2. Summary

V2 has 19 sections that describe things to build (02 to 19, and 21). **None is complete. 16 are partial and 3 are missing** (account modes, nested rooms with per-person permissions, and jobs).

The product already has most of the foundations V2 asks to reuse:

- Payments: orders, signed webhooks with de-duplication, double-entry journal with database triggers, refunds through the provider, reconciliation, maker-checker approvals, GST snapshots, payouts with KYC.
- Advertising: business accounts with staff verification, ad wallet, campaigns with review, auction, seven creative formats including a lead form, measurement and attribution, Spark Boost.
- Groups: group chats, Hoods with roles, channels, join requests and bans.
- Files: resumable uploads, scanning and quarantine, hash blocklist, photo metadata stripping, S3 storage.
- Security: OTP sign-in, authenticator codes, recovery codes, session list, new-device approval from a signed-in device (#231).
- Control: layered feature flags enforced on the server, kill switches, maintenance mode, minimum app version, eleven staff roles, append-only audit log.

The largest gaps, in the order they block other work:

1. **No account modes.** There is no General, Professional or Organisation mode, no professional profile, and a company account has exactly one owner.
2. **No price book or itemised checkout.** An order holds one description and one amount. V2 needs a quote with fee, tax and total, an explicit confirm step and receipts for every paid service.
3. **No scoped QR tokens, no scanner, no deep links.** A Hood has one reusable invite code. Group chats have no invites at all.
4. **Group chats are thin.** No settings, no real roles, no add, remove or leave endpoints, no nested rooms, no per-person permissions.
5. **No jobs module.** No job, application or hiring pipeline exists anywhere.
6. **Files stop at 1 GB** (100 MB in chats) and upload through the API server. V2 asks for 4 GB and 100 GB.
7. **Paid campaigns cannot be locked to a zone.** Only admin promotions and announcements have state and PIN targeting.

## 3. Rules that apply to every V2 task

From V2 section 01 and the owner's standing rules:

1. Audit the real code first. Extend what exists. One table, one service and one screen per concept.
2. Every new module ships behind a server-enforced flag that is **off by default**.
3. No paid V2 service is switched on until the owner approves its price and the legal review is done. Appendix B prices are proposals.
4. Every price, fee, limit and quota is admin-configurable. Nothing is hard-coded.
5. Payment is verified on the server before anything is activated. No invented results, no fake analytics.
6. Security and legal safeguards (consent, audit, accounting, minors' protections) are never behind an ordinary flag.
7. A task is done when the API, the app screen, the admin page and the tests exist, with evidence in the PR.
8. No deploy to staging or production until the owner says "deploy". Nothing goes directly to `main`.

Naming rules for new code, to avoid clashes found in the audit:

- `backend/app/jobs.py` is the background-job runner. The hiring module is named `hiring`, never `jobs`.
- New models go in their own `models_<module>.py`, new routes in `routes_<module>.py`, new app screens in `mobile/src/screens/<module>/`. `models.py` and `main.py` only get one line each.
- `Order.kind` is `String(12)`. New order kinds must fit or the column is widened in the price-book task (HGV2-07), not anywhere else.
- Zone matching has one implementation: `promotions._zone_ok` (in #219, not merged yet). Paid campaigns call it. Nobody writes a second one.
- File access has one grant entity: `MediaGrant`. Secure view and large transfer both extend it.
- Prepaid balance has one engine: the ad wallet (`ad_wallet_entries`, journal account `advertiser_wallet`). Service credits generalise it.
- Shared values, fixed now so that tasks can run in parallel: the account mode is `account_mode` with the values `general`, `professional` and `organisation`; the platform is `hush` or `glow`; the surface is `app` or `web`.

## 4. Gap map by V2 section

| V2 § | Requirement | Status | Exists today (evidence) | Missing | Task |
|---|---|---|---|---|---|
| 02 | One account, General / Professional / Organisation modes, Hush / Glow / both | MISSING | Per-module profile "Two Faces" (`routes_profile.py`); multi-account switch (`mobile/src/lib/sync.ts`) | Mode field, remembered choice, separately scoped identity, contacts, visibility and notifications | HGV2-02 |
| 02, 16 | Professional profile | MISSING | Nearest: Skill Swap (`routes_addons_b3.py`), Mentor Match (`routes_addons_b4.py`) | Skills, portfolio, experience, verification, opt-in for job applications | HGV2-03 |
| 02, 16 | Organisation workspace: departments, seats, HR, billing, audit; evidence-based verification | PARTIAL | `Advertiser` (`models_ads.py`): legal name, tax id, representative, status; staff verify `POST /admin/advertisers/{aid}/verify`; GSTIN check (`routes_ad_billing.py`); `creator_kyc` pattern | Team members, roles, departments, seats; CIN / Udyam; structured address; logo; evidence documents | HGV2-04 |
| 03 | Universal Create, reusable forms, drafts, templates, one order | PARTIAL | Create flow and drafts for posts (`routes_drafts.py`) | One Create hub for Group / Lead / Job / Meeting / Post / Ad / App Install / Share Files; duplicate, template, resubmit rejected; one itemised order | HGV2-15, HGV2-07 |
| 04 | Create a group in one screen with QR and deep link | PARTIAL | `Conv` group chats (`routes_chat.py`), limit `limits.maxGroupSize` 2 to 1024; Hoods `Town*` with roles, channels, join requests, bans (`routes_social2.py`) | Group photo, purpose, visibility, approval, expiry; add / remove / leave; linked Hush chat + Glow community from one group | HGV2-08 |
| 04 | QR modes: join, request access, lead form, meeting attendance, file access | PARTIAL | One reusable `Town.invite_code`; profile QR `MyCode` (`People.tsx`) | Token table with scope, expiry, revocation, rotation, single use, rate limits; scanner; deep links; web preview; invitation kept through install | HGV2-09, HGV2-10 |
| 04 | Batch invite, roster import with consent, approval queue, group dashboard | PARTIAL | `POST /conv` takes a member list; `TownJoinRequest` queue; counts in `town_json` | Batch invite to an existing group, roster import, per-group dashboard (scans, leads, files, calls) | HGV2-10 |
| 05 | Nested rooms, seven roles, per-room and per-person permissions, kick, block, owner transfer | MISSING | `TownChannel` is flat and readable by every member; coarse role checks (`need_role`, `RANK`); Hood kick / ban | Rooms with explicit membership, quotas, templates; permission grants and presets; live revoke enforced by server and calls; owner transfer with acceptance and step-up | HGV2-11 |
| 06 | Temporary group, finish and close | PARTIAL | Disappearing messages `Conv.fade_sec`; per-user archive | End time or completion trigger; stop messages and joins; revoke QR and file grants; end calls; receipt; scheduled purge; legal hold | HGV2-12 |
| 07 | One reusable lead form across many placements | PARTIAL | `AdCreative.lead_form` with fixed fields name, phone, email, city; `AdLead` encrypted, one per user, 90-day purge; `GET /business/leads`; `consents.py` | Form builder with versions, templates and custom questions; placements with attribution id; one response id with de-duplication; autofill; consent receipt; web form | HGV2-13 |
| 07 | Lead dashboard, export, dispute | PARTIAL | Lead list in `Business.tsx` (`BusinessLeads`) | Funnel counts, statuses, assignment, CSV / XLSX / PDF export, revoke, dispute, entitlement counters | HGV2-14 |
| 08 | 4 GB normal and 100 GB professional transfers, folders, quotas | PARTIAL | Resumable 5 MB chunks, hard cap 1 GB, chat cap `limits.fileMaxMB` 100 (`routes_uploads.py`); scan and quarantine; blocklist; S3 backend (#214, #215) | Direct multipart upload to storage, caps per account type, quota reservation, folder manifest, streaming ZIP, client checksum, pause and resume, range downloads, cost dashboard | HGV2-16 |
| 08 | Archive safety | PARTIAL | Magic-byte check and executable rejection (`family()`) | Traversal, decompression-bomb and nested-archive checks: zip, docx, xlsx and pptx are accepted unchecked | HGV2-D4 |
| 09 | View once, view three times, time-limited, download allowed | PARTIAL | `ChatMsg.kind` viewonce / snap; `opened_by`; 60-second snap link; forward blocked | View sessions counted atomically per recipient; streaming grants; watermark; access log; Android secure window; iOS capture detection; web limits shown | HGV2-17 |
| 10 | Calls with screen share, hand raise, lobby, admit, remove, permissions | PARTIAL | 1:1 calls with mute, speaker, camera switch, reconnect (`calls.py`); group mesh, default 4, max 6 (`group_calls.py`); TURN | Screen share, hand raise, in-call chat, lobby, remove, per-participant permissions, rooms above 6 (needs an SFU) | HGV2-18 |
| 10 | Official meetings | PARTIAL | Meeting Notes (`routes_addons_b8.py`), Office Hours slots (b5), Poll of Plans (b17), Plan Board (b6) | Meeting entity: agenda, participants, IST time, acceptance, reschedule, meeting id, attendance, minutes export, paid confirmation, interview feedback, recording consent | HGV2-21 |
| 11 | New-device approval from a trusted device, sessions, recovery | EXISTING (server) | `routes_device_login.py` (#231); `/me/sessions`, revoke, recovery codes (`routes_security.py`) | App screens are in #230 (open) | #230 |
| 11 | Scoped six-digit codes, step-up authentication, passkeys | PARTIAL | Authenticator codes `/me/2fa/*`; staff 2FA; guardian six-digit flow (`routes_trust.py`) as a pattern | Single-use scoped codes for group admission and sensitive content; step-up before payment, export, owner transfer, admin change; passkeys | HGV2-05 |
| 12 | Service credits | PARTIAL | Ad wallet with credit line, spend limit, auto-recharge (`routes_ad_billing.py`); journal; reconciliation; maker-checker | User and organisation credits with available and reserved balance, atomic reserve / debit / release, limits, freezes; app screens | HGV2-22 |
| 12, 03 | Itemised order: base price, fee, tax, discount, total, confirm, receipt | PARTIAL | `create_order` (`routes_money.py`) holds a description and an amount; payment methods and UPI rules (`pay_methods.py`); GST invoices for advertisers only | Price book, server quote, order lines, confirm step, receipts and consumer invoices | HGV2-07 |
| 13 | One-form campaign wizard, templates, versions | PARTIAL | Adworks: campaigns, review, pause / resume / cancel, auction, formats, "Sponsored" label, "Why this ad" (`routes_advertisers.py`, `ads_auction.py`, `routes_ad_creatives.py`) | Objectives followers, video, leads, jobs, app installs, business; templates; creative library; audience presets; edit and resubmit the same campaign with version history; appeals; app screens for creatives | HGV2-25 |
| 13 | App installs | PARTIAL | `app_install` event, de-duplication, last-touch attribution with signed click id (`routes_ad_measure.py`) | Install objective, store links, store visit vs install vs first open, install referrer, fraud checks | HGV2-27 |
| 13 | Reports | PARTIAL | Impressions, reach, frequency, clicks, spend, conversions, daily rows; audience by country and age | Click rate, video completions, invalid traffic, breakdowns by platform, state, district, zone, language, device; export | HGV2-28 |
| 14 | Hard location lock for paid delivery | PARTIAL | Promotions: states, PINs, strict mode (`promotions._zone_ok`, #219); geo tables for states, districts, PINs (`geo_india.py`); ads check country, adults-only and interests only | Paid-campaign targeting below country; cities, localities, zones, polygons, versions; fail closed on unknown location; evidence label; recheck on move; audience estimate; location pricing | HGV2-26 |
| 15 | Jobs workspace | MISSING | None. Patterns to copy: Lend-a-Hand post / sign up / confirm (`b13_needs`), scheduling (`routes_schedule.py`) | Job post, listing, application, resume, pipeline, employer dashboard, job review queue, fake-job reports | HGV2-19, HGV2-20 |
| 16 | Help and instructions by platform, mode, language, zone and app version | PARTIAL | `pages` and `page_versions` with module, versions, publish, restore (`routes_pages.py`); Speak Up tickets with reference id, evidence, history; grievance desk; appeals | Targeting by mode, language, state, district, zone, app version; scheduling; national fallback; attachments in the app's ticket form; support contacts per platform | HGV2-06 |
| 17 | Web: separate Hush and Glow sign-in pages, professional routes, organisation dashboard | PARTIAL | App web build at `/app/`; server-rendered public pages with index control (`public_site.py`); landing site | Hush and Glow web entry routes, deep-link routing, organisation web screens, cache rules for private pages | HGV2-30 |
| 18 | Flags by platform, account type, app or web, organisation, geography, version and rollout cohort | PARTIAL | Layers base → country → zone → tier → language (`config_resolver.py`); server rules (`flags_enforce.py`); kill switches, maintenance, minimum version (`middleware.py`) | Account-type, platform and surface dimensions; rollout percentage; version scope; read-only and pause-new states; written precedence. The Glow module switch only blocks `/posts` | HGV2-01 |
| 18 | Staff roles and admin panels per module | PARTIAL | Eleven roles and fourteen permission areas (`perms.py`); maker-checker; append-only audit log | Roles and panels for recruitment, leads, groups, verification, credits, transfers | HGV2-31 and each module |
| 19 | Report and block across profiles, groups, jobs, ads, calls and files | PARTIAL | Speak Up targets, appeals, bans, blocks, scan queue | Report targets for jobs, forms, meetings, rooms and transfers | HGV2-31 |
| 21 | Release tests | PARTIAL | Backend suite on every PR | The V2 test list: cross-tenant access, QR replay, kick during a call, concurrent three-view, large-file boundaries, malicious ZIP, credit race, zone boundary, and the rest | HGV2-32 |
| App. A §4 | Lead marketplace and lead packages | NEEDS DECISION | None | See decision 2 | HGV2-34 |
| App. A §8, §12 | Creator and promoter marketplace, affiliate, ticketing | MISSING | Single co-author `Post.collab`; Collab Canvas add-on | Briefs, applications, deliverables, payout on completion, disclosure label | HGV2-29 |
| App. A §9 | Subscriptions and exclusive content | PARTIAL | Plans by week, month, year with per-country price; lifecycle with grace and plan change (`routes_subs.py`); creator memberships (`routes_earn.py`) | Separate Hush and Glow plans, plan types, seats, trials, subscriber-only content, app screens to manage a plan | HGV2-24 |
| App. A §10 | Paid documents and downloads | PARTIAL | Store products and orders (`routes_store.py`); signed expiring links | Paid order → file access; download history; revocation; watermark | HGV2-23 |

## 5. Tasks

Size: S is one small pull request. M is one pull request with its API, tests and screen. L is two or three pull requests. XL is four or more. Sizes are estimates for planning and are not commitments.

Queue numbers (`vlq`): HGV2-D1 #146, HGV2-D2 #147, HGV2-D3 #148, HGV2-D4 #149, HGV2-D5 #150, HGV2-01 #151, HGV2-02 #152, HGV2-03 #153, HGV2-04 #154, HGV2-05 #155, HGV2-06 #156, HGV2-07 #157, HGV2-08 #158, HGV2-09 #159, HGV2-10 #160, HGV2-11 #161, HGV2-12 #162, HGV2-13 #163, HGV2-14 #164, HGV2-15 #165, HGV2-16 #167, HGV2-17 #168, HGV2-18 #169, HGV2-19 #170, HGV2-20 #171, HGV2-21 #172, HGV2-22 #173, HGV2-23 #174, HGV2-24 #175, HGV2-25 #176, HGV2-26 #177, HGV2-27 #178, HGV2-28 #179, HGV2-29 #180, HGV2-30 #181, HGV2-31 #182, HGV2-32 #183, HGV2-33 #166. HGV2-34 is on hold and is not in the queue.

Each task has one owner for the API. The app screens belong to vibeloop2 and the admin pages to vibeloop3 unless the row names someone else. A different owner can take a layer only by agreement recorded in the queue.

### Phase 1: identity and control

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-01 | Flag engine: account-type, platform, surface and version dimensions, rollout percentage, read-only and pause-new states, precedence order, full Glow gate | vibeloop1 | vibeloop2 (reads `/app-config`) | vibeloop3 | M | — |
| HGV2-02 | Account modes and the personal / work switch | dendo-ea | vibeloop2 | vibeloop3 | L | — |
| HGV2-03 | Professional profile | dendo-ea | vibeloop2 | — | M | HGV2-02 |
| HGV2-04 | Organisation workspace: members, roles, departments, seats, evidence-based verification | dendo-ea | vibeloop2 | vibeloop3 (verification desk) | L | HGV2-02 |
| HGV2-05 | Scoped six-digit codes and step-up authentication | dendo-ea | vibeloop2 | — | M | — |
| HGV2-06 | Help and instructions targeting, support contacts, ticket attachments | vibeloop3 | vibeloop2 | vibeloop3 | M | — |
| HGV2-07 | Price book, server quote, order lines, confirm step, receipts and invoices | vibeloop3 | vibeloop2 | vibeloop3 | L | — |

### Phase 2: groups, QR and forms

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-08 | One group model: settings, roles, add / remove / leave, linked Hush chat and Glow community | vibeloop2 | vibeloop2 | vibeloop3 | L | — |
| HGV2-09 | QR tokens for the five modes, deep links, web preview page | vibeloop1 | — | — | M | — (joining a group chat needs HGV2-08) |
| HGV2-10 | QR scanner, join and request screens, batch invite, group dashboard | vibeloop2 | vibeloop2 | — | M | HGV2-08, HGV2-09 |
| HGV2-11 | Nested rooms, permission grants and presets, kick, block, owner transfer, expiring grants | vibeloop2 | vibeloop2 | vibeloop3 | XL | HGV2-08 |
| HGV2-12 | Temporary groups and finish-and-close | vibeloop2 | vibeloop2 | — | M | HGV2-09, HGV2-11 |
| HGV2-13 | Lead forms: builder, versions, templates, placements, responses, consent receipt, web form | vibeloop1 | vibeloop1 | vibeloop3 | L | HGV2-09 |
| HGV2-14 | Lead inbox: funnel, statuses, assignment, export, dispute | vibeloop1 | vibeloop1 | vibeloop3 | M | HGV2-13 |
| HGV2-15 | Create hub with drafts, templates and resubmit | — | vibeloop2 | — | M | Each module's API |

### Phase 3: media and calls

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-16 | Large file transfer: direct multipart upload, quotas, folders, checksums, range downloads | dendo-ea | vibeloop2 | vibeloop3 | XL | Storage PR3, HGV2-33, decision 6 |
| HGV2-17 | Secure view: once, three times, time-limited; watermark; access log; capture protection | vibeloop2 | vibeloop2 | vibeloop3 | L | HGV2-D3 |
| HGV2-18 | Calls: screen share, hand raise, lobby, admit, remove, permissions; SFU for large rooms | vibeloop2 | vibeloop2 | — | XL | Decision 7; SFU host from vibeloop1 |

### Phase 4: jobs and meetings

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-19 | Hiring: job post, Hush and Glow listing, applications, job review, fake-job reports | dendo-ea | vibeloop2 | vibeloop3 | XL | HGV2-03, HGV2-04 |
| HGV2-20 | Hiring pipeline and employer dashboard | dendo-ea | vibeloop2 | — | L | HGV2-19 |
| HGV2-21 | Official meetings and interview scheduling | dendo-ea | vibeloop2 | — | L | HGV2-04 |

### Phase 5: payments

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-22 | Service credits, generalised from the ad wallet | vibeloop3 | vibeloop2 | vibeloop3 | L | HGV2-07, decision 4 |
| HGV2-23 | Paid files and documents with access on payment | vibeloop3 | vibeloop2 | vibeloop3 | M | HGV2-07, HGV2-17 |
| HGV2-24 | Subscriptions: Hush and Glow plans, plan types, seats, trials, subscriber-only content | vibeloop3 | vibeloop2 | vibeloop3 | L | HGV2-07 |

### Phase 6: advertising, zones and installs

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-25 | Campaign wizard: new objectives, templates, creative library, audience presets, versions, appeals | vibeloop3 | vibeloop2 | vibeloop3 | L | HGV2-07 |
| HGV2-26 | Zone lock for paid campaigns, location hierarchy, location pricing, audience estimate | vibeloop3 | vibeloop2 | vibeloop3 | L | #219, decision 9 |
| HGV2-27 | App-install campaigns | vibeloop3 | vibeloop2 | vibeloop3 | M | HGV2-25, decision 3 |
| HGV2-28 | Campaign reports: more measures, breakdowns, export | vibeloop3 | vibeloop2 | vibeloop3 | M | HGV2-25 |
| HGV2-29 | Creator and promoter marketplace | vibeloop3 | vibeloop2 | vibeloop3 | XL | HGV2-07, decision 17 |

### Phase 7: web

| ID | Task | API | App | Admin | Size | After |
|---|---|---|---|---|---|---|
| HGV2-30 | Hush and Glow web sign-in pages, professional routes, organisation web, cache rules for private pages | vibeloop1 | vibeloop2 (deep-link config) | — | M | HGV2-02 |

### Phase 8: safety, tests and release

| ID | Task | Owner | Size | After |
|---|---|---|---|---|
| HGV2-31 | Report targets and staff roles for the new modules | vibeloop3 | M | With each module |
| HGV2-32 | V2 release test list (V2 section 21) across modules | dendo-ea | L | Phases 1 to 6 |
| HGV2-33 | Capacity and cost model: storage, download traffic, transcoding, TURN and SFU | vibeloop1 | M | — |
| HGV2-34 | Lead marketplace and lead packages | on hold | — | Decision 2 |

### Defects found during the audit

These are faults in what is already built. They are small and come before the V2 tasks of the same owner.

| ID | Defect | Evidence | Owner | Size |
|---|---|---|---|---|
| HGV2-D1 | The Ads Desk campaign list shows notification campaigns. `GET /admin/campaigns` is defined twice and the first one wins. | `campaigns.py:94` (mounted through `push` at `main.py:113`) and `routes_advertisers.py:415` (mounted at `main.py:700`) | vibeloop1 | S |
| HGV2-D2 | The store API accepts `kind: "physical"` with no delivery flow, and a paid store item unlocks nothing. Keep the `store` switch off in production until HGV2-23. | `routes_store.py:29`, `:66`; `mark_paid` only lowers stock | vibeloop3 | S |
| HGV2-D3 | Opening a view-once message is not atomic. Two requests at the same moment can both open it. | `routes_chat.py:390-391` reads then writes `opened_by` with no row lock | vibeloop2 | S |
| HGV2-D4 | Archives are accepted without checks for path traversal, decompression bombs or nested archives. | `routes_uploads.py:33-36`, `:53`; no archive inspection in `routes_uploads.py`, `routes_trust.py` or `routes_media.py` | dendo-ea | M |
| HGV2-D5 | "Hide this ad" is saved on the device only (reported by the sweep; confirm before fixing). | `mobile/src/components/Sponsored.tsx` | vibeloop2 | S |

## 6. Who starts with what

Each session finishes its open pull requests first. The defects can start at once. The feature tasks wait for vibeloop2's trace of the owner's newer "Master Enterprise Development & Admin Control Requirements" (queue #143): the queue will not let anyone claim them before #143 is done, so that requirements from both specs land in the same task. Then:

| Session | First | Next |
|---|---|---|
| vibeloop1 | HGV2-D1, HGV2-01 | HGV2-09, HGV2-13, HGV2-14, HGV2-33, HGV2-30 |
| vibeloop2 | HGV2-D3, HGV2-08 | HGV2-10, HGV2-11, HGV2-12, app screens for phase 1 as each API merges |
| vibeloop3 | HGV2-D2, HGV2-07 | HGV2-06, admin pages for phase 1 and 2, HGV2-22 |
| dendo-ea | HGV2-D4, HGV2-02 | HGV2-03, HGV2-04, HGV2-05 |

Migrations: one session holds the migration token at a time (`vlq migration take`). Take it only when the migration file is ready, and release it when the PR merges.

## 7. Decisions for the owner

V2 section 22 lists open decisions and says not to invent values. Each item below blocks the task named. A recommendation is given where the code or the spec points to one.

| # | Decision | Blocks | Recommendation |
|---|---|---|---|
| 1 | **Prices.** Appendix B has 97 price lines from ₹1 to ₹9,999, and credit packs from ₹10 to ₹1,000. V2 calls them proposals. | Every paid task | Load them into the price book as drafts. None is active until approved in the admin panel. Sell the ₹1 to ₹9 services through credit packs, so that people do not make a bank payment for a few rupees each time. |
| 2 | **Lead marketplace.** Appendix A lets a buyer purchase leads by category and location. V2 says consent must name the recipient and purpose, and that there is no guaranteed supply. | HGV2-34 | Do not resell personal data. A "lead package" becomes a prepaid allowance of valid responses to the buyer's own form. Take legal advice before anything more. |
| 3 | **Install and lead targets.** Appendix B sells "Target 1,000 installations – ₹69". V2 forbids guaranteed installs. | HGV2-27 | Treat each line as a budget with a target. Charge only for real delivery. Show "target, not guaranteed". |
| 4 | **Prepaid credits and store billing.** Credits for VibeLoop's own services need a legal check, and app stores have rules for digital purchases inside an app. | HGV2-22 | Build behind a flag. Legal and store-policy review before it is switched on in a store build. |
| 5 | **Automatic renewal.** Today nothing renews by itself: each period is a one-time payment. | HGV2-24 | Keep it that way at launch. Add UPI Autopay later if wanted. |
| 6 | **4 GB and 100 GB files.** These are targets, not verified capacity. Today the limit is 1 GB (100 MB in chats). | HGV2-16 | Approve after the cost model (HGV2-33). Raise the limits step by step from the admin panel. |
| 7 | **Calls above six people.** The group call is a mesh with a maximum of six. Larger meetings need an SFU server. | HGV2-18 | Use the same open-source SFU already planned for Glow Live (queue task #97), after a licence check and a cost estimate. |
| 8 | **Encrypted or managed sharing.** Server-side scanning and view limits cannot work on end-to-end encrypted content. | HGV2-17 | Personal 1:1 chats stay end-to-end encrypted. Professional sharing is a disclosed managed mode the server can scan. |
| 9 | **Location evidence.** Strict zone lock needs to know where a person is. Today location is the state and PIN the person entered. | HGV2-26 | Strict campaigns need consented device location. Declared location is labelled "declared". Also needs the real district file and a Maps key. |
| 10 | **Ads in Hush.** V2 allows ads on Hush discovery and business surfaces. The owner decided earlier that Hush stays ad-free. | HGV2-25 | Keep Hush ad-free. |
| 11 | **Verification fee.** Appendix B suggests ₹49 for a company verification review. V2 says verification is evidence-based and cannot be bought. | HGV2-04 | A review fee is possible, but paying must never change the result. Owner decides whether to charge. |
| 12 | **Support addresses.** V2 asks for Hush, Glow, professional and grievance contacts. Only `support@dendo.store` exists. | HGV2-06 | Unconfigured channels stay hidden. |
| 13 | **Retention periods** for closed temporary groups, form responses (90 days today), resumes and meeting records. | HGV2-12, HGV2-13, HGV2-19, HGV2-21 | Legal review; admin-configurable with safe defaults. |
| 14 | **Passkeys.** | HGV2-05 | Later phase, after authenticator codes and device approval are in use. |
| 15 | **Feature names.** V2 proposes QR Group Factory, OneForm Relay, ZoneLock, ThreeView Vault, Finish & Close, Permission Spotlight, Campaign Resume, Work Switch, Transfer Passport and Consent Receipt, and asks for a clash check. The owner's naming rule is single-word names not used by other platforms. | App screens | Choose the final names in one naming pass before the screens ship. Code uses neutral module names. |
| 16 | **Age limit.** Professional mode, jobs, lead forms and paid services. | HGV2-02, HGV2-19 | Adults only (18+). |
| 17 | **Paying creators for briefs.** V2 says not to call it escrow. Tax deducted at source and consumer GST invoices are not built. | HGV2-29 | Review with a chartered accountant before this module starts. |

### Decisions taken (27 November 2026)

The owner told vibeloop1 on 27 November to make these decisions without further approval. Each recommendation above is adopted as the decision, with the changes noted here. All of them can be changed later in the admin panel or by the owner.

| # | Decision |
|---|---|
| 1 | Appendix B prices are the **approved launch prices**, loaded into the price book as admin-editable values. ₹1–₹9 services are sold through the ₹10–₹1,000 credit packs. No price is charged to real customers until live payment keys are in place (standing rule: no real money without the owner). |
| 2 | No resale of personal data. A lead package is a prepaid allowance of valid responses to the buyer's own form. HGV2-34 stays closed. |
| 3 | Install and lead targets are budgets with a target, charged on real delivery, shown as "target, not guaranteed". |
| 4 | Service credits are built behind a switch; switched on in store builds only after a legal and store-policy check. |
| 5 | No automatic renewal at launch. |
| 6 | Upload limits rise step by step from the admin panel after HGV2-16 and the cost model; first step 4 GB for verified professional accounts, 1 GB for others. |
| 7 | One open-source SFU (LiveKit class, licence-checked) for group calls above six and Glow Live. |
| 8 | 1:1 personal chats stay end-to-end encrypted; professional sharing is a disclosed managed mode. |
| 9 | Strict zone campaigns need consented device location; declared location is labelled "declared". |
| 10 | Hush stays ad-free. |
| 11 | Company verification review fee ₹49, refundable if the review is not done; paying never changes the result. |
| 12 | Only support@dendo.store is shown; other channels stay hidden until real addresses exist. |
| 13 | Defaults: form responses 90 days, closed temporary groups 30 days, resumes 180 days after the job closes, meeting records 1 year; all admin-configurable. |
| 14 | Passkeys in a later phase. |
| 15 | Final names: single-word names chosen in vibeloop2's naming pass (#143); code keeps neutral module names. |
| 16 | Professional mode, jobs, lead forms and paid services are 18+ only. |
| 17 | Creator marketplace payouts go through the existing payout + KYC flow; tax deduction and consumer invoices are reviewed with a chartered accountant before that module is switched on. |

### Further decisions (27 November 2026, owner delegation): Enterprise Master rows marked NEEDS_DECISION

| Row | Decision |
|---|---|
| EM-06-026 AI help assistant | Build Saathi first as help search over the published help articles and FAQ (no paid service). A large-language-model answer step is an optional Plug (provider key in Admin → Plugs), off until the owner adds a key. |
| EM-06-027, EM-17-123 Voice assistant | No paid speech service. Use the phone's own dictation for input and the self-hosted speech-to-text already in the code (auto-captions worker) once its host exists; off until then. |
| EM-11-010 Local ads, EM-11-011 Brand promotions | Allowed in Glow only, targeted with ZoneLock (state, district, PIN); never in Hush. |
| EM-13-042 Licensed music library | No paid music provider at launch. Only sounds in the media-rights registry (owner-cleared, openly licensed, or creator-declared originals). A paid licence can be added later. |
| EM-13-076 Live broadcasting | Self-hosted open-source SFU (LiveKit class) on our own AWS, the same server as large group calls (decision 7). No paid streaming provider. |
| EM-13-107 Audience analytics | Approved as aggregates only, never individuals, with groups under 20 people hidden (the existing K_MIN rule). |
| EM-16-015 Non-skippable placements | Owner rule already set: off by default; at most 6 seconds; at most 2 per person per day; never in Hush, calls, sign-in, payments or security screens. |

## 8. Where V2 and the appendices disagree

V2 wins. These are the cases that change what gets built.

| Appendix says | V2 says | What we build |
|---|---|---|
| Lead packages priced per lead (App. B) | No guaranteed lead supply; consent names the recipient | Decision 2 |
| Install targets with fixed prices (App. B) | No guaranteed installs; a store click is not an install | Decision 3 |
| "Escrow" style payouts for creator work (App. A §8 warns against the word) | Do not label credits escrow | Payout after verified completion through the existing payout system |
| Standard group maximum 1,000 (App. A §11) | Configurable limits | Already configurable: `limits.maxGroupSize`, 2 to 1024 |
| Recurring subscriptions with mandates (App. A §9) | Use the approved provider and required consent | Decision 5 |
| Paid meetings of many kinds, including interview scheduling (App. B) | Only legitimate office, business and recruitment meetings; no paid personal meetings; candidates never pay | Meeting types are an admin list; personal types are not offered; interview fees are charged to the employer only (App. B says the same) |

## 9. What this document does not cover

- The Admin Promotion Centre. It has its own map (`docs/product/ADMIN_PROMOTION_CENTRE_GAP_MAP.md`) and tasks PROMO-1 to PROMO-5.
- Media rights and the Studio tools. See the RIGHTS and STUDIO rows of `docs/MASTER_GAP_REGISTER.csv`.
- Enterprise items (capacity, reliability, compliance). See the ENT rows of the same register.
- The owner's later "Master Enterprise Development & Admin Control Requirements" (27 sections). vibeloop2 is tracing it row by row (queue #143). Where it describes a feature that is also in V2, its rows point at the HGV2 ids here, so each feature has one task.

Every HGV2 task and defect above has a row in `docs/MASTER_GAP_REGISTER.csv`. All of them except HGV2-34 also have a task in the shared queue.
