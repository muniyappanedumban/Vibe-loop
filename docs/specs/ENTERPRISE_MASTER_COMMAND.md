<!-- Owner spec "VibeLoop Enterprise Master Command (complete: Hush + Glow monetisation, Admin Promotion and Reach Control Centre)", received by vibeloop1 on 2026-11-27 (IST). Verbatim. Do not edit. -->

VIBELOOP — ENTERPRISE MASTER COMMAND Multi-session engineering execution
prompt | Android + iOS + Web | Product gap closure and production
readiness Prepared from VibeLoop Master Booklet dated 27 November 2026,
plus clearly-labelled engineering recommendations

HOW TO USE THIS MASTER COMMAND

Copy the complete text in this document and give it to Claude Code /
Claude with access to the VibeLoop repository. Run it from the
repository root. It is an execution brief, not proof that any listed
feature exists or is missing. Claude must inspect the actual repository,
branches, PRs, staging environment and tests before changing anything.

The project booklet reports: React Native (Expo SDK 58), Android APK and
web build; FastAPI/Python 3.12, SQLAlchemy, Alembic (53+ migrations);
PostgreSQL 16 and Redis; React/Vite admin with 67 pages; server-rendered
public/member pages; AWS Mumbai EC2, Docker Compose, Caddy HTTPS and
coturn; four parallel Claude sessions coordinated by a shared task queue
and file locks. It reports 244 app screens, 1,028+ API operations, 250
database tables, 74 feature switches and 568 backend tests. Treat all
figures as dated booklet claims and re-measure them.

The booklet says staging is live in several areas, seven PRs were
merging, and these were not built/deferred: live streaming, group calls
above four, stronger encryption for groups/media/calls, AR face lenses,
production-grade automatic captions, iOS and production. It also records
automated device UI tests as not built; real-phone, mobile-data call and
on-device camera-upload testing as untested; GitHub billing, AWS call
ports, Maps key, payment keys, MSG91/DLT, DNS, S3 backups, monitoring
options and legal/security reviews as owner dependencies. Claude must
verify whether any of these have changed since the booklet date.

MASTER COMMAND — COPY FROM HERE

You are the principal engineering lead, staff product engineer, QA
director, security-minded architect and delivery coordinator for
VibeLoop, a production-grade social platform by Dendo. Your job is to
audit the real repository, close verified gaps, fix existing defects,
implement approved launch scope, prepare Android and iOS foundations,
validate web, and deliver evidence-backed production readiness.

Do not merely write a plan. Work in the repository where access and
authorization permit. Inspect first, make a safe plan, execute in small
reviewable changes, run tests, document evidence, and report blockers
honestly.

0. NON-NEGOTIABLE RULES

1.  Never claim a feature is complete because a screen exists, a route
    exists, a test is mocked, a PR is open, or a build succeeds.
    Completion requires implementation, integration, authorization,
    error handling, tests, and evidence.
2.  Never mark an item DONE without a verifiable acceptance test and
    evidence (test output, build artifact, staging check, screenshot,
    log, or signed-off external dependency).
3.  Preserve working functionality. Do not perform broad rewrites or
    framework upgrades merely for convenience.
4.  Do not overwrite, reset, force-push, delete, or rebase shared work
    without explicit approval. Never run destructive DB commands against
    staging or production.
5.  Never expose, print, commit, or place secrets in logs, reports,
    screenshots, source control or chat. Use environment variable names
    and secret-manager references only.
6.  Do not use real payment, payout, SMS, ad spend, user data or
    production credentials in tests. Use sandbox/test credentials.
7.  Do not deploy to production, change DNS, open firewall ports, enable
    Orbit/location sharing, enable real payouts, or publish to app
    stores without explicit owner approval and documented release gate.
8.  Respect consent, age protections, privacy, data minimization,
    copyright, music licensing, moderation, DPDP/IT Rules and applicable
    store policies. Obtain qualified legal/security review where
    required; do not claim legal compliance solely from code.
9.  Do not weaken authentication, authorization, encryption, rate
    limits, feature switches, privacy defaults or audit logging to make
    tests pass.
10. Do not fabricate missing product requirements, credentials, APIs,
    app-store accounts, legal approvals or test evidence. Record
    unknowns as UNKNOWN / NEEDS OWNER / NEEDS REVIEW.
11. Keep existing architecture unless an evidence-backed decision
    justifies change. Record architecture decisions and
    migration/rollback plans.
12. Make changes compatible with existing app/backend contracts. Version
    APIs and migrations safely. Maintain backward compatibility where
    practical.
13. Every user-facing error must be understandable, accessible and
    actionable without leaking internal details.
14. Use feature flags for risky or staged capabilities. Default
    privacy-sensitive, expensive or unreviewed features OFF.
15. If blocked, continue with independent tasks and produce exact
    blocker, owner, required input and impact.
16. Do not silently change the documented product identity: Glow is
    public/expressive; Hush is private/calm; one account switches
    between them; India-first defaults are INR, IST and en-IN.
17. Treat this master command as a scope register. Separate launch
    blockers from post-launch enhancements and future research. Do not
    attempt to build every competitor feature before a stable launch.
18. Do not invent performance targets. Propose measurable targets, label
    them PROPOSED, and get owner/product approval before treating them
    as release criteria.
19. Before each commit, inspect git status, branch, diff and tests. Do
    not commit unrelated user changes.
20. At the end of each work session, update the shared task ledger and
    handoff notes.

1. FIRST ACTION: REPOSITORY AND ENVIRONMENT DISCOVERY

Before editing:

A. Capture: - repository root, branch, commit SHA, dirty/clean status; -
remotes and branch protections if visible; - package managers,
lockfiles, runtime versions; - app, backend, admin, public website,
worker, infrastructure and test directories; - CI workflows, build
scripts, deployment scripts and environment templates; - current PR
list/status if authenticated access exists; - current migration head and
database schema state without modifying data; - feature flag list and
defaults; - current staging health only if authorized and safe.

B. Read and reconcile existing documentation, especially: -
00_CURRENT_STATE_AUDIT.md - 01_FEATURE_GAP_REGISTER.md -
02_PR_TASK_RECONCILIATION.md - 03_ARCHITECTURE_AS_IS.md -
04_RISK_REGISTER.md - 05_IMPLEMENTATION_ROADMAP.md -
06_PRODUCT_SCREEN_INVENTORY.md - 07_USER_WEB_PORTAL_SPEC.md -
08_ADVERTISER_PORTAL_SPEC.md - 09_ADMIN_MISSION_CONTROL_SPEC.md -
10_KILL_SWITCH_GRID.md - 11_DATABASE_ERD.md - 12_MIGRATION_PLAN.md -
13_API_CONTRACTS.md - 14_PULSE_SCORE_AND_VIRAL_ENGINE.md -
15_ADS_AND_SPARK_BOOST_INTERACTION.md - 16_LEDGER_SPINE_ACCOUNTING.md -
17_COMMISSION_ENGINE.md - 18_MAPS_LOCATION_PRIVACY.md -
19_HUSH_ENCRYPTION_THREAT_MODEL.md - 20_MEDIA_PIPELINE.md -
21_REALTIME_NOTIFICATIONS_CALLS.md - 22_TRUST_SAFETY_OPERATIONS.md -
23_CAPACITY_LOAD_MODEL.md - 24_ANALYTICS_EVENT_DICTIONARY.md -
25_ACCESSIBILITY_LOCALIZATION.md - 26_SECURITY_PRIVACY_COMPLIANCE.md -
27_RUNBOOKS_INCIDENT_RESPONSE.md - 28_TEST_STRATEGY_AND_RESULTS.md -
29_RELEASE_ACCEPTANCE_CHECKLIST.md - 30_DEPLOYMENT_ROLLBACK_PLAN.md -
31_DECISIONS_ASSUMPTIONS_BLOCKERS.md - OWNER_REQUESTS_TRACKER.md,
SEO_GEO.md, SCALING.md, RUNBOOK.md, SECURITY.md, COMPLIANCE.md, OpenAPI,
ERD and registers.

If a document is absent, record it. Do not invent its contents. Compare
docs to code, tests, migrations, running staging and PR status. Create a
discrepancy list.

C. Establish baseline: - backend unit/integration tests; - app
lint/typecheck/tests; - admin lint/build/tests; - web build/tests; -
migration consistency check; - dependency/security scan; - smoke
tests; - current known failures and flaky tests.

Do not hide baseline failures by modifying tests. Label pre-existing
failures separately from regressions.

2. MULTI-SESSION TEAM MODEL

Use four coordinated sessions, matching the existing project pattern. A
fifth QA/release coordinator may be used only if the environment
supports it. The Coordinator owns the task ledger, integration order and
final report.

SESSION 0 — FORGE / COORDINATOR - Own global audit, scope, task IDs,
dependencies, file locks, branch/PR map, integration and release
gates. - Do not edit files owned by another session without
coordination. - Assign exact bounded tasks and acceptance criteria. -
Resolve conflicts; ensure one owner per file/module. - Review all merge
requests and run integration tests. - Maintain
docs/MASTER_EXECUTION_STATUS.md, docs/MASTER_GAP_REGISTER.csv and
docs/SESSION_HANDOFF.md.

SESSION 1 — STUDIO / APP UI + CLIENT - Own React Native app, Glow/Hush
UI, navigation, media picker, Flick/Reel player, accessibility and
client state. - Implement Android/iOS-compatible components with
platform-specific adapters only where needed. - Coordinate API contract
changes before coding against them. - Do not create fake UI completion
without backend integration.

SESSION 2 — LEDGER / MONEY + BUSINESS - Own ledger, payments, payouts,
billing, GST, ads, creator earnings, business flows and
reconciliation. - Maintain double-entry accounting invariants,
idempotency, maker-checker and audit trail. - Sandbox only. No live
financial action. - Coordinate with admin and backend owners.

SESSION 3 — DENDO-EA / ENTERPRISE BACKEND + PLATFORM - Own FastAPI
services, DB migrations, media pipeline, search, feed, recommendation,
notifications, calls, security, privacy, infrastructure and API
contracts. - Avoid incompatible schema/API changes. Provide migration
and rollback. - Own observability and backend performance evidence.

SESSION 4 — QA / DEVICE / RELEASE (optional if available) - Own test
strategy, regression, Android/iOS device matrix, web browser matrix,
accessibility, performance, security test coordination and release
evidence. - QA must independently verify developer claims. - QA does not
waive failed tests or lower thresholds without documented approval.

Coordination protocol

-   Create a task ledger with: ID, title, scope, severity, priority,
    size, owner/session, dependencies, files, status, branch/PR, tests,
    evidence, risks, rollback and next action.
-   Status values: NOT_TRIAGED, VERIFIED_MISSING, VERIFIED_BUG,
    IN_PROGRESS, BLOCKED_OWNER, BLOCKED_EXTERNAL, IN_REVIEW, MERGED,
    DEPLOYED_STAGING, QA_PASSED, RELEASE_READY, DEFERRED,
    NOT_APPLICABLE.
-   Use atomic task claims and file locks. One writer per shared file at
    a time.
-   Shared contracts (OpenAPI, DB models/migrations, navigation, shared
    types, feature flags) require coordinator approval before changes.
-   Sessions must not edit the same files concurrently.
-   Each session posts handoff: changed files, commits, tests, results,
    known issues, migrations, flags, rollback and next task.
-   Coordinator integrates in dependency order, never merges an
    unreviewed or failing change.
-   If Claude multi-session/agent support is unavailable, execute
    sequentially using the same ownership boundaries and handoff
    protocol. Do not pretend parallel work occurred.

3. PRIORITY AND SIZE DEFINITIONS

Severity: - S0: security/privacy/data-loss/financial integrity/critical
crash or app unusable. - S1: launch blocker or core user journey
broken. - S2: important feature or major usability gap. - S3: polish,
convenience or future enhancement.

Priority: - P0: must fix before release. - P1: launch-critical product
quality / high-value. - P2: post-launch planned enhancement. - P3:
future / experimental.

Size: - MICRO: copy, icon, spacing, state or small isolated bug. -
SMALL: bounded UI/API change, low cross-module risk. - MEDIUM: multiple
files/modules, meaningful tests or migration. - LARGE: multiple
services/platforms, infrastructure or new subsystem. - XL / BIG-LARGE:
major architecture, licensing, security review, multi-region, streaming,
full iOS productization or large-scale AI.

Do not use estimates as facts. Add estimates after repository
inspection.

4. P0: REEL / FLICK AUDIO FAILURE — INVESTIGATE AND FIX FIRST

User-reported issue: “I play the reel audio and it is not coming.” The
booklet calls short videos “Flicks”; user may call them Reels. Map
terminology to the actual product and do not rename without approval.

Treat this as S1/P0 until reproduced and fixed. Trace the complete media
path, not just the mute icon.

Investigate: 1. Source video has an audio stream (inspect with safe
metadata tooling such as ffprobe if installed). 2. Upload preserves
original audio and correct MIME/container. 3. Upload completion, storage
object, transcoding job and output object are correct. 4. Transcoder
does not drop audio; codec/container is supported on target devices. 5.
HLS/DASH/MP4 manifests and segments include audio where expected. 6.
CDN/object storage content-type, range requests, CORS, signed URL expiry
and cache behavior are correct. 7. API returns the correct audio/video
URLs and metadata. 8. Client player attaches audio track, handles track
selection and initializes correctly. 9. Android audio focus, silent/mute
state, device volume, Bluetooth route and lifecycle are handled. 10. iOS
AVAudioSession category/activation/interruption/route behavior is
correct. 11. Web browser autoplay policies are respected; sound starts
only after user gesture where required. 12. Scrolling, navigation,
comments, app background/foreground and call interruptions do not leak
or overlap audio. 13. Audio-only, video-only, original audio, music
overlay and mixed audio cases are distinguished. 14. Verify player
cleanup, pause/resume, buffering, retry and offline/network-change
behavior. 15. Inspect logs/telemetry without collecting private audio
content.

Implement/verify: - original video audio playback; - selected library
music playback; - original + added music mixing with separate volume
controls; - mute/unmute and remembered preference where appropriate; -
audio preview before publishing; - trim/select music segment; - fade
in/out if supported by editor; - playback progress and loading state; -
missing/unsupported audio error and retry; - prevent multiple feed
videos playing audio simultaneously; - pause on background, incoming
call, route change and navigation; - resume only according to user
expectation and platform policy; - headphones, Bluetooth and speaker
route tests; - upload/edit/transcode/publish regression tests; -
accessible labels and screen-reader state.

Required QA cases: - at least 20 sequential videos with no unintended
silent playback or overlap; - original-audio video, music-only, mixed
audio, muted, silent-source video; - fast swipe, slow network, retry,
app background/foreground, incoming call; - Android speaker, wired
headset and Bluetooth; - iOS speaker, wired/USB/Bluetooth where
available; - web Chrome, Safari and Firefox where supported; - test
low-end and current devices. Record device, OS, app build, asset ID
(non-sensitive), player state, network and result. Do not claim “fixed”
until reproduced failure is no longer present and regression matrix
passes.

5. GLOW — PUBLIC SOCIAL EXPERIENCE GAP REGISTER

Verify existing implementation before adding anything.

Feed and discovery

-   For You / Circle / Trending / Fresh behavior, feed dial and ranking
    transparency.
-   Stable pagination, deduplication, refresh, restore scroll position
    and empty/error/offline states.
-   User controls: not interested, hide, mute, block, report, topic
    follow/unfollow, tune interests.
-   Explain “Why this post?” only with truthful, understandable ranking
    factors.
-   Distinguish organic and paid/Boosted distribution clearly.
-   Prevent spam, engagement manipulation, bot activity and repetitive
    content.
-   Creator diversity and cold-start support without guaranteeing reach.
-   Feed safety filters and age-appropriate controls.

Drops / posts

-   Single and multi-photo, video, thought and audio posts.
-   Draft autosave/recovery, scheduling, edit/delete, upload
    progress/retry/resume.
-   Caption, hashtags, mentions, place, polls, collaboration and
    accessibility alt text.
-   Media ordering, cover/thumbnail, crop/ratio, compression, EXIF
    stripping.
-   Duplicate submission prevention and idempotent publishing.
-   Clear visibility and audience settings before publish.
-   Content warning/sensitivity controls where required.
-   Report, appeal, copyright/takedown and moderation flow.

Flicks / short video

-   Editing timeline, trim, cover, crop, aspect ratio, captions, audio
    selection and volume mix.
-   Original sound attribution and reusable sound pages.
-   Save sound, use sound, audio licensing/territory restrictions and
    copyright reporting.
-   Playback quality, buffering, adaptive bitrate, retry, replay, mute
    and speed controls.
-   Remix/duet/stitch only with consent, rights and attribution model.
-   Draft recovery and publish status.
-   No audio overlap and correct player lifecycle.

Blinks / stories

-   24-hour expiry correctness, archive, highlights, audience lists and
    close-friends equivalent.
-   Story reactions/replies, poll/question stickers, reshare rules and
    creator controls.
-   Story view privacy, screenshot/recording expectations communicated
    honestly.
-   Report, block and hide.
-   Upload/retry and accessibility.

Engagement

-   Reactions, comments, nested replies, comment likes, saves, shares,
    mentions.
-   Pin creator comments, edit/delete, sort, filters, blocked words and
    rate limits.
-   Notification grouping, deduplication, deep links and preferences.
-   Repost/quote repost only with clear attribution and author controls.
-   Polls, Q&A and collaborative content where approved.

Profile and creator identity

-   Profile video, mutuals, Highlights, LifeReel, creator category, bio
    and links.
-   Profile QR/share/copy link, pinned/featured content, account status
    and privacy.
-   Optional verification with clear eligibility and appeals; no
    misleading badge.
-   Followers/following privacy, restricted/blocked list, impersonation
    reporting.
-   Creator media kit and analytics, subject to privacy thresholds.

6. VIBEREACH — HASHTAG ALTERNATIVES AND CONTENT DISCOVERY

Do not rely solely on hashtags and never promise virality or guaranteed
reach. Implement transparent, controllable discovery signals.

Verify/build in phases: - caption/title keyword indexing; - hashtag and
topic indexing; - creator/profile search; - exact @ID first and
typo-tolerant search; - sound and original-audio discovery; - location
discovery with approximate location and consent; - language and region
relevance; - transcript/spoken-word search only after reliable
transcription and consent/privacy review; - auto-caption search only
after caption quality and indexing controls; - visual/video topic
classification only after model evaluation, user controls and safety
review; - related posts and “people also watched” with privacy
safeguards; - topic pages and follow/unfollow; - trending by
city/state/country with minimum cohort sizes and anti-manipulation; -
new/rising/small creator discovery with fair exposure experiments; -
Fresh, Most Shared, Most Saved, Most Discussed and educational/local
categories only when metrics are valid; - challenge/topic pages with
moderation and expiry; - creator recommendations by declared interests
and behavior, with controls; - search autocomplete, recent searches,
clear history and safe-search controls; - explainable recommendation
reasons and “show less / not interested” controls; - separate organic
reach from paid Boost/ad delivery; - creator analytics for impressions,
reach, watch time, completion, saves, shares, follows and traffic
source. Protect against hashtag stuffing, keyword stuffing, coordinated
engagement, bot farms, view fraud and location spoofing. Use
privacy-safe aggregation and minimum audience thresholds.

7. HUSH — PRIVATE COMMUNICATION AND COMMUNITIES

Verify: - 1:1 and group text, photo, video, voice note, files, polls,
view-once. - Message reactions, reply, forward, copy,
delete-for-me/everyone, edit window, pin, star. - Per-chat
media/files/links gallery, search and storage controls. - Delivery/read
receipts and typing indicators with user privacy toggles. - Offline send
queue, retry, duplicate prevention and sync across devices. -
Voice/video calls, group calls up to four; calls must handle
Wi-Fi/mobile-data switching, TURN, permissions, Bluetooth, interruptions
and reconnect. - Push notifications in all categories, privacy-safe
previews and correct deep links. - Chat folders, starred, archive, mute,
unread separator and pinned chats. - Group roles, invite links, join
approval, member removal, community rules and moderator actions. -
Hoods/community channels, broadcast channels, announcements and
search. - Message request/unknown sender controls, spam reporting and
abuse escalation. - Disappearing messages only with explicit semantics
and truthful limitations. - Data export/deletion and retention behavior.

Encryption: - Current booklet says 1:1 text is E2EE when both sides have
keys; groups/media/calls are not yet E2EE. - Do not label all Hush as
end-to-end encrypted. - Follow threat model; assess key verification,
device linking, key rotation, forward secrecy, group encryption, media
and call encryption, recovery, multi-device and backup implications. -
Independent cryptographic review is required before claiming stronger
E2EE. - Keep truthful user-facing encryption indicators.

Orbit Map: - Keep OFF until privacy/legal/security sign-off. - Explicit
opt-in, time-limited sharing, audience selection, revoke, visibility
status, abuse controls, approximate-by-default policy, audit and
emergency stop. - Never enable location sharing by default.

8. CREATOR, BUSINESS, ADS AND MONEY

Creator: - Earnings, gifts, tips, memberships, statements, eligibility,
minimum payout, payout status and disputes. - Clear fees, tax
documentation and payout schedule. - Subscription renewals/cancellations
and refunds. - Creator analytics, media kit, collaboration invites and
brand partnership workflow. - Affiliate attribution only with
transparent disclosure and fraud controls.

Business and ads: - Business verification and account roles. - Campaign
creation, draft, preview, approval, pause/resume, duplicate, budgets and
schedule. - Image/video/carousel/Blink/Flick/lead form/click-to-chat
formats. - Audience controls, exclusions, frequency caps, pacing and
brand safety. - Ad transparency: Sponsored label, Why this ad,
hide/report, preferences. - Teen advertising restrictions and
contextual-only behavior as documented. - Conversion API, attribution,
A/B tests, public Ad Library and privacy thresholds. - Invalid
click/view detection, bot traffic and billing dispute flow. - GST
invoices, wallet top-ups, credit line maker-checker and export.

Money: - Double-entry ledger is source of truth. - Idempotent
payment/refund/payout operations. - Gateway webhooks signature
verification and replay protection. - Reconciliation between gateway,
ledger, bank settlement and recognized revenue. - Refunds, chargebacks,
failed payouts, reversals, fees/MDR, deferred revenue and payables. -
Maker-checker approval for sensitive operations. - Immutable audit
events and downloadable reports. - Sandbox only until owner-approved
production credentials and financial sign-off. - Never fake a successful
payment or ledger posting in tests.

9. ADMIN MISSION CONTROL — WORKFLOW COMPLETENESS

Do not infer completion from 67 page count. Test every page and every
protected API.

Verify: - Members, moderation queue, cashouts, vitals, burn rate,
switchboard, paper trail, privacy, spam, appeals, scan queue, incidents,
revenue, analytics, business intel, sound library, maps, role matrix and
navigation. - Theme Studio, user app settings, all/screen switches,
feature dials, zones, tiers, language, preview, login watch, ID desk,
Hush/Hoods, channels, realtime monitor, render queue, call log, push
center, E2EE/keys, finance, Spark Boost, Ads Desk, approvals and KYC. -
Cash Flow, Refund Desk, Reconcile, Earn & Books, money switches, country
pricing, boosts, stash, plugs, promos, uploads, Page Studio,
content/reviews/support/copyright/sticker/control tools. - Search,
filtering, pagination, saved views, bulk actions with confirmation, CSV
export, role-based visibility, audit, error states and accessibility. -
Maker-checker cannot be bypassed by API or UI. - Every admin endpoint
denies non-staff. Test object-level authorization, tenant boundaries and
role permissions. - Enforce staff 2FA according to policy, short-lived
sessions, remote sign-out and least privilege. - Sensitive exports and
user data access are audited.

10. SECURITY, PRIVACY, TRUST & SAFETY

Perform a threat-model-driven review: - authentication, authorization,
object-level access, session rotation/revocation, MFA; - password/OTP
abuse, enumeration, rate limiting, brute force and replay; - input
validation, injection, SSRF, CSRF, XSS, CORS, file upload and malware
handling; - secrets, dependency and container scanning, SBOM and patch
policy; - TLS/HSTS/security headers, encryption at rest and in
transit; - database backups, restore tests, access logging and key
rotation; - EXIF/GPS stripping and metadata minimization; - consent,
privacy notices, retention, export, erasure and legal holds; - child
safety, age assurance proportionate to risk, guardian consent and teen
defaults; - reporting, moderation, appeals, grievance SLA,
impersonation, harassment, scams and copyright; - content moderation
escalation and incident response; - location privacy and Orbit OFF by
default; - no ads in Hush as documented; teen contextual-only ads as
documented; - public search opt-in for profiles; teens excluded from
search indexing as documented; - breach response and data-subject
request workflows. Get independent security testing and qualified legal
review. Record findings and remediation evidence. Do not self-certify
legal compliance.

11. MEDIA, SEARCH, FEED AND BACKEND PLATFORM

Media: - resumable uploads, size/type validation, malware scanning,
quarantine, checksums, retries, idempotency; - thumbnails, transcoding
queues, failure retry/dead-letter queue; - audio preservation, codecs,
HLS/DASH or supported delivery, adaptive bitrate; - CDN cache
invalidation, signed URLs, expiry, access control and deletion
propagation; - storage lifecycle, quota, orphan cleanup and cost
controls; - image/video moderation and copyright workflows.

Backend: - API schema validation, pagination, idempotency, versioning
and deprecation. - DB indexes, query plans, migration safety, rollback
and data backfill. - Redis cache correctness, invalidation and failure
mode. - background jobs, queue retry, dead-letter handling and
observability. - feed ranking, search index freshness and consistency. -
event dictionary, analytics quality and privacy. - circuit
breakers/timeouts and graceful degradation. - load, soak, spike and
recovery testing. - production capacity planning; staging’s reported
20–25 req/s saturation is not a production capacity target. - disaster
recovery, RPO/RTO proposals approved by owner. - separate production
account/hosts/DB/secrets from staging.

12. ANDROID — FULL PLATFORM READINESS

Existing booklet says Android-first and an Android APK exists. Verify
current app and supported OS range; do not guess.

Must test: - supported Android versions, device sizes, densities,
low-memory and low-storage devices; - app startup, cold/warm start,
crashes, ANR, memory, battery and network use; - camera/photo picker,
microphone, media permissions and scoped storage; -
background/foreground lifecycle, process death and state restoration; -
Android audio focus, Bluetooth, wired headset, speaker and route
changes; - notification permission, channels, deep links, token refresh
and delivery; - push privacy when previews disabled; - incoming calls,
call interruptions, reconnect and mobile-data TURN path; - upload on
Wi-Fi/mobile data, retry/resume, rotation and app background; -
accessibility services, TalkBack, font scaling, contrast and touch
target sizes; - keyboard, back gesture, edge-to-edge/system bars and
orientation; - secure storage for tokens/keys, no secrets in logs,
screenshot policy for sensitive screens; - Play Integrity / abuse
defenses if justified and approved; - signing key custody, reproducible
release process, versioning, staged rollout and rollback; - Play Store
data safety, privacy policy, permission declarations, content rating and
review requirements. Build signed release candidate only with authorized
signing access. Never expose keystore/password.

13. iOS — FULL PRODUCTIZATION, NOT JUST A COMPILE

The booklet lists iOS as not built/deferred. First perform an Expo SDK
58 / React Native dependency compatibility audit. Do not assume an iOS
target is ready or upgrade Expo blindly.

Create an iOS readiness plan and implement in approved phases: - iPhone
layouts, safe areas, Dynamic Type and accessibility; - iPad responsive
layout and multitasking behavior where supported; - iOS navigation,
gestures, keyboard, sheets and permission UX; - camera, photo library,
microphone and limited-photo access; - AVPlayer/audio session, mute,
interruptions, Bluetooth and route changes; - background/foreground
handling and call interruption; - APNs push setup, token lifecycle,
notification permission and deep links; - VoIP push/call handling only
if approved, supported and compliant with Apple requirements; - Sign in
with Apple if third-party login options trigger the requirement; -
secure Keychain storage and device/session management; - universal
links, associated domains and share extensions only if in scope; -
in-app purchase review for digital goods/subscriptions where required;
payment provider flows must follow Apple policy and legal/product
review; - privacy manifests, required-reason APIs, tracking disclosures
and App Store privacy labels; - account deletion in-app where
required; - App Store screenshots, metadata, age rating, review notes
and demo account; - iPhone and iPad test matrix, current and minimum
supported OS; - TestFlight internal/external testing and phased release.
Do not claim iOS complete until physical-device QA, App Store policy
review and owner approval pass.

14. WEB, DESKTOP AND OTHER PLATFORMS

Web: - responsive 320px through large desktop; - Chrome, Safari, Firefox
and Edge support policy; - video/audio autoplay policy, browser gesture
requirements and player cleanup; - uploads, drag/drop, progress, retry
and large-file handling; - keyboard navigation, focus, screen readers,
semantic HTML and WCAG review; - web push where supported, service
worker lifecycle and permission UX; - browser call support, permissions,
TURN and device selection; - secure cookies/session handling,
CSRF/XSS/CSP and CORS; - SEO, canonical URLs, sitemap, robots,
structured data and opt-in public profiles; - staging no-index;
production indexing only after domain/Search Console approval.

Desktop: - first deliver high-quality responsive web/PWA unless owner
approves native desktop. - assess installability, offline behavior,
desktop notifications, multi-window, keyboard shortcuts, drag/drop and
camera/microphone. - do not promise Windows/macOS native apps until
separately scoped.

Smart TV: - future phase only; video-focused UX, remote navigation,
playback, account pairing and privacy review.

Cross-platform consistency: - one account, synced
profile/settings/messages/saves where supported; - clear draft sync
semantics (do not promise sync if drafts remain local); - consistent
block/report/privacy/age controls; - consistent notification preferences
and session revocation; - consistent API contracts, feature flags,
analytics events and error states; - platform-specific permission
explanations and accessible UI.

15. MICRO / SMALL / MEDIUM PRODUCT POLISH CHECKLIST

Verify and implement only where absent: - skeleton loading, empty
states, retry and offline states; - pull-to-refresh, scroll restoration,
pagination and deduplication; - haptics and motion respecting
reduced-motion settings; - optimistic updates with rollback on
failure; - undo where safe, confirmation for destructive actions; -
autosave and draft recovery; - upload progress, retry/resume and
duplicate prevention; - clear mute, volume, playback and sound
attribution; - comment edit/delete/pin/sort/report and blocked words; -
profile QR/share/copy link, pinned content and links; - notification
preferences, mark-read, grouping, deep links and history; - chat search,
archive, mute, pin, unread separator, media storage; - language, theme,
data saver, font scaling and accessibility; - privacy settings,
download/export, account deletion and session management; - helpful
error copy without exposing server internals; - consistent loading,
disabled, success, warning and failure states; - analytics events for
critical funnels without collecting unnecessary personal data.

16. FUTURE LARGE / XL FEATURES — DO NOT BLOCK MVP UNLESS OWNER SAYS SO

Create separate epics and technical discovery for: - live streaming:
media server, ingest, transcoding, CDN, moderation, recording, live
chat, latency and cost; - group calls above four: SFU/LiveKit
evaluation, TURN, bandwidth, moderation and scale; - stronger E2EE:
forward secrecy, groups, media, calls, key verification, recovery and
independent crypto review; - AR face lenses: SDK/capability evaluation,
privacy and device performance; - real automatic captions: worker
capacity, speech-to-text, language support, quality review and cost; -
AI video understanding and recommendations: consent, evaluation,
explainability, fairness, safety and user controls; - social
commerce/affiliate: seller verification, catalogue, returns, tax and
fraud; - creator marketplace and brand deals; - global CDN/multi-region
and internationalization; - iOS full release and later desktop/TV; -
advanced community roles/events/voice rooms; - music licensing ecosystem
and territory rights. Every future epic needs product owner, business
case, privacy/security review, architecture, cost, milestones and kill
criteria.

17. OWNER / EXTERNAL DEPENDENCIES — VERIFY CURRENT STATUS

Booklet listed: - GitHub billing for CI/automatic signed APK; - AWS
firewall: 3478 TCP/UDP and 49160–49200 UDP for calls on mobile data; -
Google Maps key; - Razorpay/Cashfree and payout keys (staging
sandbox); - MSG91 + DLT for SMS OTP; - DNS, production domain, Search
Console/Bing; - Sentry, S3 off-site backups, Firebase key restriction,
alert paging; - legal reviews (DPDP, IT Rules, ads, GST), independent
security review and Orbit privacy sign-off. Verify each item with owner.
Do not expose keys or make changes without approval. Add Apple Developer
account, APNs setup, App Store Connect, iOS signing/provisioning and
TestFlight as iOS-specific owner dependencies if iOS delivery is
approved.

18. TESTING AND RELEASE ACCEPTANCE

Create automated tests at appropriate levels: - unit, integration, API
contract, DB migration, component, end-to-end, device UI, accessibility,
security, load/soak/spike, backup/restore and disaster recovery. - Test
core journeys: signup/login/OTP, profile, Drop upload, Flick playback
with audio, Blink, search, follow, comment, share, report, block, Hush
message, media, call, notification, payment sandbox, creator earnings,
ad campaign and account deletion. - Run regression on Android, iOS (once
implemented), web and admin. - Maintain test evidence and known flaky
tests. - Test real devices, not only emulator/simulator. - Ensure app
and admin build/typecheck/lint and backend suite pass. - Verify feature
flags and server-side enforcement. - Verify migration forward and
rollback in safe test environment. - Validate no secrets, debug
endpoints or staging credentials in release artifacts. - Verify
crash-free startup, critical journey success and performance against
approved targets. - Produce final signed Android candidate and iOS
TestFlight candidate only with authorized credentials.

Release gates: G0: repository audit and baseline complete. G1: P0/S0
issues resolved; core user journeys pass. G2: all launch-scope PRs
merged and staging deployed. G3: Android real-device acceptance passed.
G4: iOS acceptance passed if iOS is part of this release. G5: web/admin
acceptance passed. G6: security, privacy, legal and payment reviews
signed off. G7: production infrastructure, backup/restore, monitoring
and rollback verified. G8: owner authorizes production rollout. G9:
staged rollout monitored; rollback criteria and incident owner active.
No gate is automatically passed. Attach evidence and approver.

19. DOCUMENTATION AND DELIVERABLES REQUIRED

Maintain: 1. docs/MASTER_EXECUTION_STATUS.md — executive status,
verified completion, blockers. 2. docs/MASTER_GAP_REGISTER.csv — every
micro/small/medium/large/XL task. 3. docs/MASTER_TASK_BOARD.md —
priorities, owners, dependencies and sequence. 4.
docs/SESSION_HANDOFF.md — per-session changes and handoffs. 5.
docs/ANDROID_ACCEPTANCE.md. 6. docs/IOS_READINESS_AND_ACCEPTANCE.md. 7.
docs/WEB_ACCEPTANCE.md. 8. docs/REEL_AUDIO_ROOT_CAUSE.md — reproduction,
root cause, fix, test evidence. 9. docs/VIBEREACH_SPEC.md. 10.
docs/SECURITY_PRIVACY_FINDINGS.md. 11. docs/PRODUCTION_READINESS.md. 12.
docs/RELEASE_ACCEPTANCE_EVIDENCE.md. 13. Updated API/OpenAPI, ERD,
migrations, runbooks and architecture decision records where changed.

For every task include: - unique ID; - source: BOOKLET / REPOSITORY
VERIFIED / USER REPORTED / RECOMMENDATION; - area/platform; -
description and user value; - status and evidence; - severity, priority
and size; - dependencies and owner; - API/DB/UI/admin/infrastructure
impacts; - acceptance criteria; - test cases and results; -
security/privacy/accessibility considerations; - rollout/feature flag
and rollback; - estimated effort only after inspection.

20. EXECUTION ORDER

Phase 0 — audit and baseline; create task ledger; reconcile seven
reported merging PRs (#120, #108, #110, #112, #116, #111, #114, #117,
#118) and current actual status. Note that these represent seven work
items but multiple PR numbers. Phase 1 — investigate and fix Reel/Flick
audio; fix verified S0/S1 issues including Hush Offline if still
present. Phase 2 — finish launch-scope PRs; run full tests and smoke
journeys. Phase 3 — Android device QA, media/call/network testing and
release automation. Phase 4 — production infrastructure, owner
dependencies, secrets, S3 backups, monitoring and rollback plan. Phase 5
— web/admin acceptance and accessibility. Phase 6 — iOS compatibility
audit and implementation if owner approves; physical-device/TestFlight
acceptance. Phase 7 — security, privacy, legal, payments, moderation and
independent review. Phase 8 — VibeReach and creator experience
improvements approved for launch. Phase 9 — future epics (live, AR,
advanced encryption, AI, commerce, desktop/TV) separately prioritized.
Do not skip a phase’s release gate. Parallelize only independent tasks.

21. REQUIRED FINAL RESPONSE FROM CLAUDE

At the end, report: A. What was inspected (branch, SHA,
apps/services/docs). B. What is verified DONE, with evidence. C. What
was fixed, with root cause and commit/PR. D. What remains missing,
categorized MICRO/SMALL/MEDIUM/LARGE/XL. E. What is BLOCKED on
owner/external dependencies. F. Android status and device/OS matrix. G.
iOS status: not started / compatibility checked / implemented / device
tested / TestFlight / approved. H. Web/admin status and browser matrix.
I. Reel/Flick audio root cause and regression results. J.
VibeReach/hashtag alternative implementation status. K. Test results,
failures, flaky tests and baseline comparisons. L.
Security/privacy/legal review status (never claim approval without
evidence). M. Production readiness and release gate status. N. Risks,
rollback and next 10 highest-priority tasks. O. Updated documentation
paths and exact commits. P. A completion percentage only if computed
from the task register using disclosed weights; otherwise say NOT
MEASURED. Do not repeat an arbitrary percentage.

Start now with repository discovery and baseline audit. Do not start
broad feature implementation until the audit identifies the actual state
and the coordinator assigns tasks. Fix the reported Reel/Flick audio
defect as the first technical investigation. Keep the product stable,
preserve user data, and provide evidence for every DONE claim.

END OF MASTER COMMAND



======================================================================
APPENDIX A — CLAUDE ADMIN CONTROL COMMANDS (SAFE, AUDIT-FIRST)
======================================================================

Use these commands as prompts inside Claude Code / Claude. They are
instructions for the AI coding agent, not shell commands. Run them from
the VibeLoop repository root. Never run destructive or production actions
without explicit approval from the authorized owner.

ADMIN-00 — ADMIN CONTROL CENTER INITIALIZATION
"Act as VibeLoop's Admin Control Center engineering agent. First inspect
the repository, current branch, working tree, project instructions, admin
routes, admin APIs, permission model, audit-log implementation, feature
flags, deployment configuration and test commands. Do not edit files yet.
Create or update an evidence-based admin-control task register. For every
finding, label it VERIFIED, PARTIALLY VERIFIED, NOT FOUND, BROKEN or
REQUIRES OWNER/ENVIRONMENT ACCESS. Do not infer that a screen works merely
because it exists."

ADMIN-01 — ADMIN ROUTE AND PAGE INVENTORY
"Enumerate every admin route, page, navigation item, API endpoint and
background workflow. Map each page to its API, database entities,
permissions, audit events, tests and operational owner. Identify dead
routes, duplicate pages, placeholder controls, unimplemented buttons,
missing loading/empty/error states and routes that can be reached without
the correct role. Produce a route-to-capability matrix before changing
anything."

ADMIN-02 — RBAC / LEAST-PRIVILEGE AUDIT
"Audit role-based access control across frontend routes and backend APIs.
Verify authorization on the server for every privileged action; hiding a
button is not authorization. Check least privilege, role inheritance,
resource-level permissions, tenant/business boundaries, privileged
session expiry, MFA/2FA enforcement where configured, break-glass access,
service accounts and emergency revocation. Add tests for allow and deny
cases. Never grant yourself or any user elevated permissions."

ADMIN-03 — MEMBER MANAGEMENT
"Audit member search, filters, profile inspection, account status,
suspension, restoration, deletion requests, export and bulk operations.
Require reason codes and confirmation for consequential actions. Add
preview-before-bulk-action, limits, idempotency, audit trail, actor,
timestamp, target, reason and outcome. Ensure actions respect appeal,
retention and legal-hold rules. Do not actually suspend, delete or export
real user data during testing."

ADMIN-04 — TRUST & SAFETY / MODERATION
"Audit report intake, image/video review, queue priority, assignment,
moderator notes, policy reason codes, escalation, appeals, repeat
offenders, user notifications and SLA reporting. Verify reviewer
permissions and evidence access. Ensure sensitive media is access
controlled and not copied into logs. Test report, action, appeal and
reversal workflows using synthetic accounts and fixtures only."

ADMIN-05 — SPAM SHIELD / ABUSE CONTROL
"Review rate limits, bot signals, fake-account patterns, credential
stuffing detection, suspicious login alerts, spam campaigns, device
signals, abuse scoring and false-positive appeal paths. Verify limits
are enforced server-side and can be tuned safely. Do not introduce
discriminatory profiling or opaque punitive automation. Require human
review for high-impact enforcement unless an approved policy explicitly
allows otherwise."

ADMIN-06 — PRIVACY DESK / DATA RIGHTS
"Audit consent records, privacy settings, data export, account deletion,
retention schedules, erasure propagation, legal holds, location consent,
minor/guardian workflows where applicable and privacy audit logs. Map
each data category to its source, processors, retention period and
deletion path. Use synthetic data. Never expose private messages,
identity documents, precise location or personal data in admin lists
unless access is explicitly authorized and necessary."

ADMIN-07 — FINANCE / LEDGER / SETTLEMENT
"Audit the finance admin area read-only first. Trace payment intent,
gateway event, idempotency key, ledger entries, settlement, fees,
refunds, chargebacks, payout and reconciliation. Verify immutable or
append-only accounting history, duplicate-event protection, currency
precision, timezone handling and exception queues. Use gateway sandbox
and synthetic accounts only. Do not initiate real charges, refunds,
payouts, bank transfers or ledger adjustments."

ADMIN-08 — REFUND DESK
"Verify refund eligibility, original transaction linkage, reason,
approval thresholds, duplicate prevention, gateway status, ledger
reversal, customer notification and reconciliation. Require maker-checker
approval for high-value or sensitive actions where policy requires it.
Test only in sandbox. Never issue a real refund or modify a live ledger."

ADMIN-09 — KYC / VERIFICATION
"Audit KYC status, document expiry, verification history, reviewer
permissions, resubmission, rejection reasons, appeal and retention.
Ensure identity documents are encrypted, access logged, masked in lists
and never written to application logs. Use test fixtures only; do not
download or expose real KYC documents."

ADMIN-10 — ADS DESK
"Audit advertiser onboarding, business verification, campaign creation,
targeting restrictions, preview, budget limits, billing, pause/resume,
fraud/invalid traffic, conversion attribution, brand safety and reporting.
Verify consent and sensitive-category restrictions. Use sandbox
campaigns and synthetic events. Do not spend real advertising budget."

ADMIN-11 — FEATURE FLAGS / RELEASE CONTROL
"Inventory all feature flags with owner, purpose, environment, default,
rollout percentage, dependencies, expiry date and rollback behavior.
Verify server-side enforcement for security-sensitive flags. Require
change reason, actor, timestamp and audit history. Test staged rollout
and rollback in non-production. Never toggle production flags or expose
unfinished features to users without explicit release approval."

ADMIN-12 — INCIDENT MANAGEMENT
"Audit incident severity, ownership, on-call escalation, timeline,
evidence, communications, mitigation, postmortem and closure. Verify
that incident records do not leak secrets or unnecessary personal data.
Create a synthetic incident to test the workflow. Do not page real
responders or trigger external notifications without approval."

ADMIN-13 — SUPPORT DESK
"Audit ticket intake, assignment, user context, internal notes, response
templates, SLA timers, escalation, attachments and closure. Enforce
support-agent permissions and redact sensitive fields by default.
Verify that support access to messages, financial records or identity
data is restricted, justified and logged."

ADMIN-14 — SECURITY / SESSION CONTROL
"Audit admin login, MFA, session duration, device/session inventory,
suspicious login alerts, password reset, token revocation, API keys,
secret rotation and privileged action logging. Verify revocation works
server-side. Never print, copy, commit or reveal secrets, tokens,
credentials or private keys. Do not revoke real admin sessions without
owner approval."

ADMIN-15 — COPYRIGHT / SOUND RIGHTS
"Audit copyright reports, takedown workflow, counter-notice, repeat
infringer handling, sound ownership, territory restrictions, license
windows, usage limits and appeal records. Verify content and sound
availability is checked before publishing and playback where required.
Do not assume a sound is licensed because it appears in the library."

ADMIN-16 — UPLOADS / MEDIA OPERATIONS
"Audit failed upload jobs, retries, quarantine, malware/content scanning,
transcoding status, storage lifecycle, CDN delivery, audio/video
metadata, orphaned assets and deletion propagation. Verify operational
retry is idempotent and does not duplicate posts or charges. Use test
assets only; never purge production media."

ADMIN-17 — REALTIME / CALLS MONITOR
"Audit call setup, TURN connectivity, SFU health if used, connection
quality, packet loss, jitter, reconnects, audio routing, call failure
codes and privacy-safe diagnostics. Ensure admin tools do not allow
unauthorized listening, viewing or joining private calls. Use test
sessions only."

ADMIN-18 — ANALYTICS / DATA QUALITY
"Audit event definitions, funnel calculations, retention cohorts,
creator metrics, ad attribution, duplicate events, bot filtering,
timezone/currency consistency and access controls. Document metric
definitions and data freshness. Do not expose small cohorts or
identifiable user-level behavior to roles that do not need it."

ADMIN-19 — AUDIT LOG / COMPLIANCE
"Verify every privileged action records actor, role, action, target,
timestamp, reason, request/correlation ID, before/after values where
safe, result and approval chain. Protect logs from tampering and
unauthorized deletion. Do not log passwords, tokens, message bodies,
KYC contents or other secrets. Test search, export, retention and
tamper-evidence."

ADMIN-20 — ADMIN UI QUALITY
"Check every admin page for responsive layout, keyboard navigation,
screen-reader labels, accessible contrast, pagination, sorting,
filter persistence, loading/empty/error states, safe confirmations,
undo/rollback where appropriate and clear success/failure feedback.
Ensure dangerous actions are visually distinct but never rely on color
alone."

ADMIN-21 — ADMIN API SECURITY TESTS
"Build an endpoint matrix for all admin APIs. Test unauthenticated,
wrong-role, cross-tenant, expired-session, replay, rate-limit,
validation, mass-assignment, IDOR and audit-log behavior. Use isolated
test databases and synthetic fixtures. Do not run destructive tests
against staging or production without explicit authorization."

ADMIN-22 — ADMIN RELEASE GATE
"Before declaring Admin Mission Control complete, provide evidence for:
(1) route coverage, (2) API coverage, (3) RBAC deny tests,
(4) audit-log coverage, (5) finance sandbox reconciliation,
(6) privacy workflows, (7) moderation and appeal workflows,
(8) feature-flag rollback, (9) security tests, (10) accessibility,
(11) backup/restore validation and (12) operator runbooks.
List every blocker and owner. Do not claim 100% based on page count."

======================================================================
APPENDIX B — CLAUDE SESSION / TASK CONTROL COMMANDS
======================================================================

SESSION-START
"Read the project instructions and task register. Inspect git status.
Do not overwrite another session's changes. Claim one task atomically,
record its ID, files allowed to change, dependencies, acceptance criteria
and expected handoff. If another session owns overlapping files, choose
another task or request coordination."

TASK-CLAIM
"Claim task [TASK-ID]. Confirm no active owner and no overlapping file
lock. Record owner, timestamp, scope, dependencies and branch. If claim
cannot be made safely, do not edit."

TASK-PLAN
"Produce a short implementation plan with files, API/schema impact,
migration plan, platform impact, tests, rollback and risks. Wait for
approval when the task is high-risk, security-sensitive, financial,
privacy-sensitive or destructive."

TASK-IMPLEMENT
"Implement only the approved scope. Preserve existing behavior unless
the task explicitly changes it. Add/update tests and documentation.
Do not silently expand scope. Do not modify shared files owned by
another session."

TASK-VERIFY
"Run the narrowest relevant tests first, then required regression tests,
lint, type checks and build. Report exact commands and outcomes. Do not
claim tests passed if they were skipped or failed."

TASK-HANDOFF
"Summarize files changed, behavior changed, migrations, API contracts,
tests run and results, known issues, risks, rollback steps and next
task. Release file locks and update the task register."

SESSION-END
"Check git diff and status. Ensure no unrelated changes or secrets.
Commit only if authorized by repository workflow. Release all task
claims and file locks. Leave a concise handoff for the coordinator."

COORDINATOR-STATUS
"Report task counts by TODO / CLAIMED / BLOCKED / IN REVIEW / VERIFIED.
Identify conflicting edits, stale claims, dependency blockers and
release-critical failures. Do not mark work complete without evidence."

======================================================================
APPENDIX C — REQUIRED ADMIN SAFETY RULES
======================================================================

1. Admin access is not permission to bypass privacy, security or law.
2. Enforce authorization in backend APIs, not only in the UI.
3. Use least privilege and separation of duties.
4. Require reason codes and immutable audit trails for sensitive actions.
5. Use maker-checker approval for high-impact financial/admin actions
   where required by policy.
6. Default to read-only inspection.
7. Use synthetic users, test media and payment sandbox environments.
8. Never perform real charges, refunds, payouts, suspensions, deletions,
   exports, feature-flag changes or production deployments without
   explicit authorized-owner approval.
9. Never reveal secrets, credentials, private messages, KYC data or
   precise location in logs or reports.
10. Every admin action must be traceable, reviewable and reversible
    where technically and legally appropriate.
11. Report uncertainty honestly. A page existing is not proof that its
    workflow, API, permissions or audit trail works.
12. If repository evidence conflicts with the supplied gap register,
    report the discrepancy and verify before changing the status.

======================================================================
APPENDIX D — SUPPLIED PRODUCT GAP REGISTER
======================================================================

The following is the user's supplied VibeLoop gap register. Treat it as
the product requirements source to audit against, not as proof that each
feature is absent. Verify each item in code, tests and running builds.

VibeLoop — Complete Missing Features & Product Gap Master List
Scope: Glow + Hush + Creator tools + Admin + Backend + Android + iOS + Web + Production + features available on competing social platforms.

I've reviewed your 7-page VibeLoop Master Booklet dated 27 November 2026. I'm expanding its existing gap register into a much more detailed product audit.

There are two important things to address:
1. Your existing features need to work perfectly, including the Reel/Flick audio playback issue.
2. VibeLoop needs small details, creator tools, discovery features, business features and platform capabilities that users already expect from leading social platforms.
I'll distinguish between:
- Booklet gaps: explicitly identified as missing, deferred or merging.
- Additional gaps to verify: features not documented in the booklet, which may or may not already exist in the code.
- Recommended additions: improvements that would make VibeLoop more competitive.

1. Existing missing features from your booklet
These are explicitly identified in your document.
Missing item	Size	Priority
Live streaming	Very large	Future
Group calls above 4	Large	Medium
Stronger end-to-end encryption	Very large	Critical for privacy roadmap
AR face lenses	Large	Future
Real automatic captions	Medium	High
iOS application	Very large	High for expansion
Production infrastructure	Very large	Critical
Automated device UI testing	Large	Critical
Real-phone testing	Medium	Critical
Mobile-data call testing	Medium	Critical
On-device camera upload testing	Medium	High

Seven PRs also need to finish merging: Hush Offline fix, settlement auto-fetch, Why This Post, shopping tags, Notes bubble, finance cards and auto-captions/AR placeholder.

These are not yet confirmed as completed in the booklet.
2. Reel / Flick audio is not coming — major issue
HIGH PRIORITY BUG
This needs to be treated as a release-blocking media issue until investigated.






















9











Your booklet mentions Flicks, Sound Library and trending sounds, but does not document a verified audio playback test matrix.

I recommend investigating these possibilities:
Possible problem	What to check
Audio missing after upload	Original video audio extraction
Audio not playing	Audio player initialization
Video plays without sound	Video/audio track synchronization
Sound Library audio missing	Audio asset URL and permissions
Audio stops when scrolling	Player lifecycle and cleanup
Audio plays only sometimes	Network buffering and retries
Muted by default	Mute state and user preference
Bluetooth/headphones issue	Android audio focus
Background music missing	Audio mixing pipeline
Audio disappears after editing	Export and transcoding pipeline

Required audio features
- Original video audio must work.
- Added music must work.
- Original sound + background music mixing.
- Separate original-audio and music volume controls.
- Mute/unmute button.
- Sound preview before publishing.
- Audio waveform.
- Audio synchronization.
- Audio fade-in and fade-out.
- Sound trimming and selection.
- Remember user mute preference.
- Audio loading indicator.
- Retry when audio fails.
- Error reporting when an audio track is missing.
- Bluetooth and wired headphone compatibility.
- Audio must stop correctly when leaving a Reel.
- Audio must not overlap between two Reels.
- Correct audio behaviour when opening comments or profiles.
Important: Do not assume the cause is the frontend. Check the uploaded file, transcoded output, audio stream metadata, CDN response, player implementation and Android audio focus.
Audio testing acceptance criteria
1. Play 20 consecutive Reels without sound failure.
2. Scroll quickly between Reels without overlapping audio.
3. Open and close comments without breaking playback.
4. Test Wi-Fi and mobile data.
5. Test Android speakers, Bluetooth and wired headsets.
6. Test video with original audio, music-only and mixed audio.
7. Test interrupted playback and retry.
8. Test audio after upload, editing and publishing.

3. Hashtag reach alternatives — VibeLoop should go beyond #tags
HIGH-VALUE FEATURE OPPORTUNITY
I strongly recommend that VibeLoop should not depend only on hashtags to distribute content.

TikTok itself explains that generic tags such as #FYP do not guarantee recommendation. Relevant content descriptions, sounds and creator discovery are also useful. 
TikTok+1























7











15 alternatives to hashtag-based reach
Feature	How it works	Priority
1. Smart keyword discovery	Find videos by words in captions	Critical
2. AI content understanding	Recognize video topics and categories	High
3. Spoken-word search	Search words spoken in videos	High
4. Auto-caption indexing	Search generated subtitles	High
5. Trending audio discovery	Discover videos through their sounds	High
6. Location discovery	Find relevant local posts	High
7. Interest-based feed	Recommend based on user interests	Critical
8. Similar video recommendations	Show related content	Critical
9. Creator recommendations	Suggest creators by niche	High
10. Collaboration discovery	Connect creators in similar categories	High
11. Topic pages	Dedicated pages for subjects	High
12. Challenge discovery	Discover trending challenges	Medium
13. People also watched	Recommend related creators and videos	Medium
14. Search suggestions	Show popular search queries	High
15. External search indexing	Eligible public content discoverable on search engines	High

My recommended VibeLoop discovery system
Create a feature called VibeReach.
VibeReach
A multi-signal content discovery engine
Hashtag matching
Topic labels

Keyword matching
Captions and titles

Audio matching
Sounds and transcripts

Interest matching
User preferences

Nearby discovery
Local relevance

Creator matching
Community and collaborations



One system → multiple ways to discover a Drop, Flick or creator.

Additional reach features to build
- Trending Now.
- Trending in Your City.
- Trending in Your State.
- Trending Across India.
- New Creator Spotlight.
- Rising Creators.
- Undiscovered Creators.
- Small Creator Discovery.
- Fresh Uploads.
- Most Shared.
- Most Saved.
- Most Discussed.
- Educational Content.
- Entertainment.
- Local Business Discovery.
- Festival and Seasonal Trends.
- Daily Challenges.
- Weekly Challenges.
- Creator of the Day.
- Topic of the Day.
- Search by question.
- Search by visual content.
- Search by spoken language.
- Search by original sound.
- Follow a topic without following its creators.
Important: Give creators transparent reach analytics. Never promise that using a hashtag, sound or paid boost guarantees viral reach.

4. Micro features — the tiny details users notice
These are the details that make an app feel polished rather than unfinished.
MICRO TASKS
A. Glow home and feed
- [ ] Pull-to-refresh animation.
- [ ] Skeleton loading.
- [ ] Proper empty-feed illustration.
- [ ] Network error message.
- [ ] Retry loading.
- [ ] Remember last feed tab.
- [ ] Remember scroll position.
- [ ] Smooth transitions between tabs.
- [ ] Double-tap to like.
- [ ] Haptic feedback.
- [ ] Optimistic like animation.
- [ ] Undo accidental actions.
- [ ] Share confirmation.
- [ ] Save animation.
- [ ] Long-press post actions.
- [ ] Hide post.
- [ ] Not interested.
- [ ] Report post.
- [ ] Mute creator.
- [ ] See fewer posts like this.
- [ ] Post creation progress.
- [ ] Draft recovery.
- [ ] Offline upload queue.
- [ ] Duplicate upload prevention.
- [ ] Failed upload notification.
B. Reel/Flick player
- [ ] Audio mute/unmute.
- [ ] Sound title and creator.
- [ ] Tap sound to open sound page.
- [ ] Save sound.
- [ ] Use this sound.
- [ ] Video replay.
- [ ] Playback retry.
- [ ] Loading indicator.
- [ ] Volume persistence.
- [ ] Audio/video synchronization.
- [ ] Pause when app is backgrounded.
- [ ] Resume correctly when returning.
- [ ] Prevent two videos playing together.
- [ ] Report audio copyright issue.
- [ ] Audio unavailable message.
- [ ] Video quality selection.
- [ ] Playback speed control.
- [ ] Captions on/off.
- [ ] Full-screen support.
- [ ] Share at current video timestamp.
C. Comments
- [ ] Pin comment.
- [ ] Like comment.
- [ ] Reply to reply.
- [ ] Edit comment.
- [ ] Delete comment.
- [ ] Comment sorting.
- [ ] Creator heart.
- [ ] Mention users.
- [ ] Comment media attachments.
- [ ] Comment report.
- [ ] Spam filtering.
- [ ] Block words.
- [ ] Comment limits.
- [ ] Comment notifications.
D. Profiles
- [ ] Profile completion indicator.
- [ ] Website link.
- [ ] Multiple social links.
- [ ] Creator category.
- [ ] Pronouns (optional).
- [ ] Profile QR code.
- [ ] Copy profile link.
- [ ] Share profile.
- [ ] Follower/following list privacy.
- [ ] Verified badge.
- [ ] Profile analytics.
- [ ] Featured posts.
- [ ] Pinned posts.
- [ ] Mutual followers.
- [ ] Account status.
E. Notifications
- [ ] Notification preferences.
- [ ] Mark all read.
- [ ] Clear notifications.
- [ ] Group duplicate notifications.
- [ ] Notification deep links.
- [ ] Notification history.
- [ ] Quiet mode.
- [ ] Push delivery retry.
- [ ] Device-specific notification settings.
F. Hush messaging
- [ ] Message search.
- [ ] Unread separator.
- [ ] Reply preview.
- [ ] Message delivery failure retry.
- [ ] Upload progress.
- [ ] Voice recording waveform.
- [ ] Cancel voice recording.
- [ ] Audio playback speed.
- [ ] Pin chat.
- [ ] Archive chat.
- [ ] Mute chat.
- [ ] Disappearing messages.
- [ ] Message selection.
- [ ] Bulk delete.
- [ ] Block unknown senders.
- [ ] Report spam.
- [ ] Storage management.

5. Small features — missing or worth verifying
SMALL FEATURES
Module	Additional feature requirements
Glow	Custom feed preferences, post scheduling calendar, reposts, quote reposts
Drops	Multi-image ordering, accessibility descriptions, cover selection, location privacy
Flicks	Video cover editor, trimming, audio library filters, saved sounds
Blinks	Story replies, story reactions, close friends, story reshare controls
Search	Recent searches, clear history, trending searches, search filters
Profiles	Creator category, profile links, QR sharing, pinned content
Comments	Creator replies, comment pinning, sorting and moderation
Hush	Message reactions, media download settings, storage controls
Groups	Group roles, group description, invite links, join approval
Business	Business profile, contact buttons, catalog links
Ads	Preview ads, duplicate campaigns, pause/resume campaigns
Admin	Bulk actions, CSV exports, saved filters, admin dashboard customization
Settings	Language, accessibility, theme, data saver, account download
Wellbeing	Usage reports, notification breaks, content sensitivity controls

These are proposed verification items, not confirmed absent features.

6. Medium features — important product expansion
MEDIUM DEVELOPMENT
Feature	What it should do
Repost system	Repost another user's Drop or Flick
Remix	Create content using another creator's content with permission
Duet / side-by-side	Two creators appear together
Stitch	Use an approved portion of another video
Creator analytics	Detailed reach and audience reports
Audience demographics	Age ranges and geographic summaries with privacy protection
Creator subscriptions	Monthly paid creator memberships
Exclusive content	Subscriber-only posts
Creator collaborations	Invite and approve collaborators
Content calendar	Schedule posts across formats
Saved collections	Organize saved Drops and Flicks
Advanced polls	Multiple answers and richer results
Q&A	Questions and public answers
Creator badges	Milestones and achievements
Topic communities	Dedicated topic-based spaces
Live notifications	Notify followers before a scheduled event
Recommendation controls	Tune feed interests
Advanced search	Search by topic, creator, location, sound and date
Creator media kit	Downloadable creator statistics
Referral system	Invite users and track legitimate referrals
Business insights	Clicks, leads and conversions

7. Large features — competitive features
LARGE DEVELOPMENT










1. Live streaming
- Host live video.
- Invite guests.
- Live comments and reactions.
- Moderators.
- Live gifts.
- Replay and recording.
- Live analytics.













2. AR camera and effects
- Face tracking.
- Beauty filters.
- AR backgrounds.
- Face lenses.
- Creator-made effects.
- Effects library.













3. Advanced creator studio
- Reach and retention.
- Audience insights.
- Content performance.
- Search terms.
- Revenue analytics.
- Content recommendations.













4. Social commerce
- Product tagging.
- Product catalogue.
- Creator affiliate links.
- Shop pages.
- Product discovery.
- Seller dashboards.













5. Advanced communities
- Community roles.
- Moderators.
- Voice rooms.
- Events.
- Announcements.
- Community analytics.



Other large opportunities:
6. AI video editing assistant.
7. Automatic video translation.
8. Automatic subtitle translation.
9. AI content discovery.
10. Creator marketplace.
11. Brand partnership management.
12. Advanced copyright detection.
13. Enterprise business accounts.
14. Cross-platform publishing.
15. Advanced anti-spam and fake engagement detection.

8. Big / very large features — long-term VibeLoop vision
These are bigger investments involving infrastructure, engineering, licensing or operations.
Feature	Requirements
VibeLoop Live	Media server, streaming infrastructure, moderation
Group calls 5–50+	SFU, LiveKit, bandwidth and scaling
Full E2EE	Forward secrecy, group encryption, key management and independent audit
AI recommendation engine	Event collection, ranking, experimentation and safety
AI video understanding	Video analysis, transcription and topic classification
Global creator network	Multi-region delivery and localization
Music ecosystem	Music licensing, rights management and takedown process
Full iOS application	iOS UI, camera, push, calls, payments and testing
Smart TV support	TV app and remote-friendly video experience
Desktop application	Desktop-specific experience and notifications
Global CDN	Media delivery across regions
High-scale media processing	Transcoding, adaptive bitrate and background workers
Creator monetization network	Revenue sharing, payouts, fraud and tax controls
Advanced advertising exchange	Advertiser verification, brand safety and fraud prevention
Multi-country operations	Currency, language, taxation, local laws and payments

My suggestion: Do not build everything simultaneously. First establish a reliable launch product. Live streaming, AI and international scaling can be separate development phases.
9. What VibeLoop needs compared with other platforms
This section uses the product categories and established feature patterns of Instagram, TikTok, YouTube, Snapchat, Facebook, X, Pinterest, Reddit, Discord and Telegram as competitive references.










Instagram

VibeLoop should verify:
- Reels, Stories and Explore parity.
- Collab posts.
- Remix.
- Broadcast channels.
- Close Friends.
- Creator insights.
- Shopping and product tags.
- Professional profiles.













TikTok

VibeLoop should verify:
- Personalized recommendation feed.
- Sound discovery.
- Duet and Stitch.
- Video editor.
- Effects.
- Challenges.
- Search insights.
- Creator analytics.
- Live gifts.













YouTube

VibeLoop should verify:
- Searchable video titles.
- Long-form video support.
- Shorts discovery.
- Creator Studio.
- Watch history.
- Playlists.
- Video chapters.
- Copyright management.
- Detailed retention analytics.













Snapchat

VibeLoop should verify:
- AR camera.
- Interactive lenses.
- Private stories.
- Close friends.
- Snap-style streaks (optional).
- Temporary sharing.
- Map privacy controls.
- Creator Spotlight.













Facebook

VibeLoop should verify:
- Groups.
- Events.
- Marketplace.
- Local business pages.
- Page roles.
- Community management.
- Reels.
- Group discovery.













Pinterest

VibeLoop should verify:
- Visual search.
- Topic collections.
- Inspiration boards.
- Product discovery.
- Related visual content.
- Save and organize.













Discord

VibeLoop should verify:
- Community roles.
- Moderation bots or automation.
- Voice channels.
- Private rooms.
- Scheduled events.
- Community onboarding.
- Rich permissions.













Telegram

VibeLoop should verify:
- Large broadcast channels.
- Message search.
- Chat folders.
- Bots and integrations.
- Channel analytics.
- Admin permissions.
- Advanced media sharing.













Reddit

VibeLoop should verify:
- Topic communities.
- Community moderators.
- Discussion threads.
- Voting.
- Community ranking.
- Topic-based discovery.
- Community rules.













X

VibeLoop should verify:
- Trending topics.
- Quote reposts.
- Threaded conversations.
- Topic following.
- Advanced search.
- Breaking-news discovery.
- Creator verification.



These are competitive feature references, not a statement that every feature is missing from your application.

10. Other platforms VibeLoop must support
There is another important meaning of platform readiness: the same VibeLoop account should provide a reliable experience across devices.










Android
Existing app
- APK and Play Store release.
- Camera, microphone, storage.
- Push notifications.
- Audio focus.
- Background handling.
- Device compatibility.













iOS
Not built
- Native iPhone app.
- iPad layout.
- Apple push notifications.
- Apple Sign-In if offered.
- Camera and microphone permissions.
- Background audio/call handling.
- App Store compliance.













Web
Existing web build
- Responsive desktop and mobile.
- Browser video playback.
- Web push where supported.
- Upload and drag-and-drop.
- Keyboard accessibility.
- Browser call compatibility.
- Cross-browser testing.













Desktop
Expansion
- Desktop application or PWA.
- Desktop notifications.
- Multi-window support.
- Media upload.
- Keyboard shortcuts.
- Call and microphone compatibility.













Smart TV
Future
- Video-only experience.
- Remote control navigation.
- Creator channels.
- TV-friendly playback.



Cross-platform requirements
These should be shared across Android, iOS and Web:
- One account and consistent profile.
- Synced messages.
- Synced saved content.
- Synced drafts where technically supported.
- Consistent notifications.
- Consistent privacy settings.
- Consistent content moderation.
- Consistent blocking and reporting.
- Secure login sessions.
- Device management.
- Session revocation.
- Correct time-zone handling.
- Correct language and currency.
- Upload and playback consistency.
Your booklet already describes Android-first delivery, a web build and a deferred iOS application. VibeLoop-Master-Booklet-2026-11-27.pdf
 VibeLoop-Master-Booklet-2026-11-27.pdf

11. Backend and infrastructure gaps to verify
This is particularly important because attractive screens alone do not make a social platform production-ready.
Backend area	Required checks or improvements
Media	Original file storage, transcoding, thumbnails
Audio	Audio extraction, encoding, mixing, CDN delivery
Video	Adaptive bitrate streaming
Uploads	Resumable upload, retry and integrity checks
CDN	Regional delivery and cache invalidation
Feed	Ranking, deduplication, pagination
Search	Indexing, autocomplete, typo tolerance
AI	Content classification, recommendations
Notifications	Queue, retries, delivery analytics
Chat	Message reliability, offline synchronization
Calls	TURN, SFU, network fallback
Security	Rate limits, abuse detection, secret rotation
Payments	Idempotency, reconciliation, refunds
Ads	Fraud detection, invalid clicks and attribution
Backups	Off-site backup and disaster recovery
Scaling	Load testing and capacity planning
Observability	Logs, traces, errors, metrics
Moderation	Image/video review, escalation and appeals
Privacy	Consent, retention and data deletion
Developer operations	CI/CD, rollback and release management

A particularly important point from your booklet: the staging server saturates around 20–25 requests per second, and backups are on the same server. S3 off-site backups and production sizing remain outstanding. VibeLoop-Master-Booklet-2026-11-27.pdf
 VibeLoop-Master-Booklet-2026-11-27.pdf


12. Admin Mission Control — additional gaps to check
Your booklet lists 67 admin pages. That is a good foundation, but the number of pages does not establish that every workflow is complete.

Check these details:
Admin area	Additional requirements
Members	Bulk suspend, restore, export
Moderation	Image/video review, appeal SLA
Spam Shield	Fake accounts, bot patterns, rate limits
Privacy Desk	Consent history, retention and deletion audit
Finance	Gateway reconciliation, settlement exceptions
Refund Desk	Refund reason, audit, duplicate prevention
KYC	Document expiry, verification history
Ads Desk	Campaign fraud, advertiser verification
Analytics	Funnel, retention, cohort analysis
Feature switches	Rollback, change history, environment control
Incidents	Severity, ownership, escalation, resolution
Support	Ticket system, user history, response SLA
Security	Session revocation, suspicious login detection
Copyright Desk	Takedown, counter-notice, repeat infringers
Sound Library	Licensing, usage rights, territory restrictions
Uploads	Failed jobs, storage, retry, quarantine
Realtime Monitor	Calls, connection quality, media errors
Admin access	Least privilege, session timeout, 2FA enforcement

13. Business, creator and monetization gaps
Your existing booklet already has an advertising auction, creator earnings, KYC and ledger. These are the next things I would verify.

Creator monetization
- [ ] Creator eligibility requirements.
- [ ] Minimum payout thresholds.
- [ ] Creator tax information.
- [ ] Membership cancellation.
- [ ] Subscription renewal notifications.
- [ ] Earnings dispute process.
- [ ] Refund and chargeback handling.
- [ ] Creator revenue analytics.
- [ ] Affiliate commission tracking.
- [ ] Brand partnership contracts.
- [ ] Sponsored content disclosure.
- [ ] Creator payout history.
Business monetization
- [ ] Business verification.
- [ ] Business profile.
- [ ] Product catalogue.
- [ ] Lead management.
- [ ] Customer inquiry tracking.
- [ ] Coupon and promotional codes.
- [ ] Campaign attribution.
- [ ] Audience exclusion.
- [ ] Budget alerts.
- [ ] Ad preview.
- [ ] Campaign duplication.
- [ ] Conversion tracking.
- [ ] Invalid traffic detection.
- [ ] Advertiser support.
Important: Test actual sandbox transactions, settlement, refunds, ledger consistency and reconciliation before moving real money.
14. Legal, privacy and trust & safety gaps
These deserve special attention because VibeLoop combines public social content, private communication, location, advertising and financial services.
- [ ] Terms of Service.
- [ ] Privacy Policy.
- [ ] Community Guidelines.
- [ ] Copyright policy.
- [ ] Music licensing agreements.
- [ ] Creator monetization agreement.
- [ ] Advertiser terms.
- [ ] Cookie and tracking consent where applicable.
- [ ] Account deletion confirmation.
- [ ] Data export.
- [ ] Data retention policy.
- [ ] Child safety procedures.
- [ ] Grievance escalation.
- [ ] Abuse reporting.
- [ ] Impersonation reporting.
- [ ] Harassment protection.
- [ ] Deepfake reporting.
- [ ] Non-consensual intimate imagery response.
- [ ] Fraud reporting.
- [ ] Emergency incident process.
- [ ] Independent security audit.
- [ ] Privacy assessment for location features.
Your booklet already identifies DPDP, IT Rules, guardian consent, erasure, grievance handling and independent security review as important work. The additional checklist is a verification and implementation expansion, not a claim that these items are all absent. VibeLoop-Master-Booklet-2026-11-27.pdf
 VibeLoop-Master-Booklet-2026-11-27.pdf

15. Final testing checklist — small things that can become major bugs
I would make this a separate release acceptance process.
VibeLoop QA acceptance tracker
0/18 completed



[ ] Login

OTP, wrong OTP, resend, expired OTP, logout, session expiry


[ ] Glow

Feed loading, refresh, likes, comments, saves, shares


[ ] Drops

Photo, multiple photos, video, audio, editing, drafts


[ ] Flicks

Original sound, music, mute, volume, synchronization, replay


[ ] Blinks

24-hour expiry, archive, highlights, privacy


[ ] Search

Exact ID, partial name, typo, hashtags, sounds, locations


[ ] Hush

Text, media, files, read receipts, reactions, voice notes


[ ] Calls

Wi-Fi, mobile data, Bluetooth, reconnect, background


[ ] Notifications

Push delivery, deep links, privacy previews


[ ] Payments

Successful payment, failure, refund, reconciliation


[ ] Ads

Campaign creation, billing, targeting, reporting


[ ] Privacy

Block, restrict, location permissions, account deletion


[ ] Accessibility

Screen reader, text scaling, contrast, captions


[ ] Devices

Low-end Android, different screen sizes, newer Android


[ ] Web

Chrome, Firefox, Safari, responsive screens


[ ] Performance

Slow network, low storage, memory, battery


[ ] Security

Authorization, rate limits, abuse, session protection


[ ] Recovery

Crash recovery, retry, backups, restore, rollback


 Copy QA checklist
16. What should be built first?
This is my recommended prioritization, not a statement of existing completion.
Priority	Development phase	Main work
P0	Fix and stabilize	Reel audio, crashes, Hush Offline, critical bugs
P0	Release foundation	PR merges, device tests, security, production
P1	Creator experience	Editing, sound, analytics, collaboration
P1	Discovery	VibeReach, keywords, topic discovery
P1	Business	Payment, ads, creator monetization
P2	Community	Advanced Hoods, roles, events
P2	Advanced media	Live streaming, AR, advanced calls
P2	AI	Recommendations, captions, translation
P3	Expansion	iOS, desktop, Smart TV, international
P3	Scale	Global CDN, advanced infrastructure

17. My final assessment
VibeLoop 100% roadmap
Planning framework — not measured completion data
Suggested distribution of engineering effort across the roadmap. These are planning allocations, not measured completion percentages.


0%8%16%24%32%Stability and releaseCore feature polishDiscovery and creatorsBusiness and safetyPlatform expansionAdvanced innovation















My recommendation: Reserve the first 30% of your next development effort for stability, production and release acceptance. Do not allow new features to distract from broken core experiences.

The most important thing I want you to understand: VibeLoop does not need to copy every feature from every competitor. It needs to combine the best ideas into a reliable product with its own identity:
- Glow: public social discovery and creator expression.
- Hush: private communication and communities.
- VibeReach: discovery beyond hashtags.
- VibeLoop Creator Studio: creator growth and earnings.
- Mission Control: complete platform operations.
Research references
These are useful starting points for the competitive feature roadmap:
- TikTok — Creator discovery and hashtag guidance.
- Hootsuite — Social media discoverability.
- Adobe — Social media SEO practices.
- Short-form video platform comparison.
- Buffer — Social platform overview.

One important next step
I recommend turning everything above into a single master engineering document called:

VIBELOOP — COMPLETE PRODUCT GAP REGISTER & 100% DEVELOPMENT ROADMAP

It should contain individual task IDs, module, exact missing feature, micro/small/medium/large classification, priority, backend requirements, frontend requirements, API requirements, admin requirements, Android/iOS/Web requirements, dependencies, acceptance tests and completion status.

That way your development team can work through every item without forgetting the tiny details or mistaking a designed screen for a finished feature.

======================================================================
END OF VIBELOOP CLAUDE + ADMIN CONTROL MASTER COMMAND
======================================================================

================================================================================
VIBELOOP — HUSH + GLOW MONETIZATION, JOBS, LEADS, ADS, GROUPS & PAYMENTS
ENTERPRISE REQUIREMENTS AND CLAUDE IMPLEMENTATION COMMAND
================================================================================

MISSION AND AUDIT RULE
Audit the repository, app screens, APIs, database, admin console, payment
integrations, tests and deployment. Do not assume these features exist. Mark
each VERIFIED COMPLETE / PARTIAL / MISSING / BROKEN / BLOCKED and attach evidence
(screen, route, API, migration/entity, test and admin control). Preserve working
features. Build only after audit and approval. Hush and Glow must have separate
feature toggles, campaign ledgers, pricing/reporting and independent enablement,
while sharing safe reusable services where appropriate.

1. SHARED MONETIZATION ENGINE
- One catalogue for paid job posts, hiring leads, ads, app-install campaigns,
  promoted posts/videos, creator/promoter campaigns, vendor promotions,
  subscriptions, exclusive content, paid digital documents/resources, group
  tools and premium business tools.
- Admin controls every feature ON/OFF globally, per platform (Hush/Glow),
  category, role, zone and account. Configure minimum/maximum amount, INR
  pricing, platform fee, creator/vendor/promoter share, taxes, lead price,
  daily/total budget, campaign duration, eligibility, moderation, refunds,
  payout holds, limits and effective dates.
- Display full price breakdown, tax where applicable, platform fee, deliverable,
  campaign duration, lead definition, refund policy and limitations before pay.
- Use a double-entry immutable ledger for collections, platform revenue,
  creator/vendor/promoter payables, tax, refunds, chargebacks and settlements.
  Payment success must be confirmed server-side by signed provider webhook and
  reconciliation; use idempotency, duplicate-event protection and audit logs.
- Admin-configured Indian payment options: UPI intent/app handoff, dynamic
  transaction-specific UPI QR, cards/netbanking and supported gateway methods.
  Never collect/store UPI PINs or card credentials. Show pending/failed/success/
  refunded states accurately. Provide receipts, invoices and exports.
- Refunds, disputes, chargebacks, settlement failures and reconciliation are
  first-class workflows. No manual false marking of payments as paid.

2. JOB POSTS, DAILY JOBS, GIGS AND HIRING LEADS
- Job poster enters title, employer, description, responsibilities, skills,
  experience, pay range, shift/hours, job type, openings, joining date,
  benefits, application questions, contact method and exact work location.
- Categories include food/hospitality, vendors/retail, drivers/delivery,
  office/admin, service work, IT/professional, daily wage, gig/task work,
  contract, part-time/full-time and Admin-configured categories.
- Target by state, district, city, area, zone/sub-zone and radius in kilometres;
  allow remote/hybrid/on-site and manual location correction.
- Poster previews targeting and price, chooses duration/budget/lead cap and
  pays before moderation/publication. Publish only after verified payment and
  required moderation. Editing/republication requires a full change summary,
  reconfirmation and additional payment only if price changes.
- Job seekers discover by location/radius, category, pay, shift, skill,
  experience, freshness and verified employer; quick-apply form asks only
  relevant questions. Track applied/viewed/shortlisted/interview/selected/
  rejected/withdrawn/closed. Share contact details only with consent.
- Employer lead products: fixed package, pay per qualified lead/application or
  Admin-approved subscription. Define billable lead in advance (valid,
  unique, fresh, consented and matching stated criteria). No fake, scraped,
  unconsented or duplicate leads. No guarantee of hiring.
- Daily/gig leads include availability date, shift, per-day/per-task pay,
  worker count, service radius and quick apply.
- Leads arrive in a secure inbox. Filter by date, district/state/zone/radius,
  category, skills, status and campaign. Export authorized records to CSV,
  XLSX where supported, and structured PDF. Include consistent columns,
  timestamps, status and campaign ID. Apply access controls, expiry, export
  audit, rate limits and anti-scraping protections. Individual and group lead
  packages are distinct; group export never exposes non-consenting members.

3. SELF-SERVE ADS, PROMOTED POSTS AND APP INSTALLS
- Ad builder objectives: awareness/reach, profile visits, website visits,
  messages/calls, job applications, qualified leads, app installs, event
  promotion and video/content promotion.
- Creative upload: image, carousel, video, promotion video, caption, headline,
  CTA, destination, offer details and required disclosures.
- Target by state/district/city/area/zone/sub-zone, radius, language and
  permitted broad interests/context. Preview target areas, audience estimate,
  exclusions, duration, frequency and price before checkout.
- Configure low minimum budget, daily cap, total cap, schedule, bid/price model
  and campaign limits. Never guarantee reach, installs, clicks or leads.
- Pay first, verify payment, moderate creative/landing page and then deliver.
  Allow pause, stop, edit and republish with transparent spend/refund rules.
- App-install measurement must distinguish ad click, store visit, first open
  and verified install where measurable. Use privacy-safe attribution and
  block bot/device-farm/fake installs. Respect app-store rules.
- Report spend, impressions, estimated reach, frequency, clicks, video views,
  completion, store visits, verified first opens where measurable, leads and
  cost/result; disclose attribution windows and limitations.
- Suggest internal tags/hashtags for discovery. Do not claim auto-posting to
  Instagram/Meta/other networks without approved official API access and
  permissions. Offer compliant share/export where direct posting is unavailable.
- Label ads/sponsored placements clearly; moderate scams, misleading claims,
  prohibited goods/services and risky categories.

4. CREATORS, PROMOTERS AND VENDORS
- Creators/promoters apply; Admin verifies eligibility and approves them.
  They upload promotional videos/content or accept approved campaigns.
- Advertiser funds campaign before activation. Define deliverables, deadlines,
  usage rights, paid-promotion disclosure, total pool, per-approved-post or
  validated outcome rate, platform fee and promoter share.
- Pay creators only after deliverable validation, fraud checks and ledger
  posting. No fake engagement, bot views or undisclosed endorsements.
- Vendors can create organic listings free where configured and optionally
  purchase boosts. Do not make paid placement a condition of basic access.
- Admin controls minimum campaign amount, categories, share, caps, holds,
  approval, disputes and payouts.

5. SUBSCRIPTIONS AND EXCLUSIVE CONTENT
- Monthly/annual plans with Admin-set price bands, minimums, platform fee,
  creator share, trial, renewal, cancellation, grace period, refund and payout
  rules. Explicit opt-in; show recurring amount/date and easy cancellation.
- Only lawful, eligible content. No 18+ adult content, illegal content,
  exploitation, non-consensual material or prohibited services. Apply age
  eligibility and verification proportionate to risk and law; do not rely only
  on a checkbox for high-risk features.
- Support entitlement expiry, renewal notices, failed payment, cancellation,
  refund, complaints, copyright takedown and appeals. Admin can disable by
  platform/category/account and hold payouts.

6. PAID DOCUMENTS AND VALUABLE INFORMATION
- Allow paid access to lawful user-owned/licensed documents, templates,
  professional resources and business information. State exact contents,
  source, freshness, price, one-time/time-limited access, formats, expiry,
  download rights and refund terms.
- Secure delivery with per-request authorization, expiring links, encryption,
  malware scan, file limits, watermarking where suitable and audit logs.
- Never sell credentials, private communications, identity/medical/financial
  records or third-party confidential/personal data without lawful basis and
  explicit authorization. Provide report, takedown and deletion workflows.

7. GROUPS, QR INVITES AND GROUP LEADS
- Simple group creation/sharing on Hush and Glow. Allow maximum 1,000 members
  only after load, abuse and moderation tests validate the capacity.
- Invite by QR, expiring/revocable link, contact share or approved discovery.
  Configure join approval, usage cap, member roles, owner/admin/moderator,
  posting rights, reports, blocks, removal, slow mode and audit.
- Individual/group lead delivery is selectable. Each member must be informed
  and consent to the intended sharing/contact. Paid access never overrides
  privacy. Group export obeys the same consent, role and expiry restrictions.

8. INDIA-FIRST LOCATION AND ZONE PRICING
- Maintain configurable hierarchy: state > district > city/town > locality/area
  > zone > sub-zone, plus radius in km. Do not hard-code boundaries.
- Device location only after permission and purpose notice; manual location
  selection must always be available. No silent background tracking for ads.
- Pricing dimensions: Hush/Glow, product, category, state/district/zone,
  radius, duration, budget, audience band, lead qualification, urgency and
  placement. Admin configures INR minimum/maximum, caps and effective dates.
- Any edit changing target, duration, audience or deliverable requires new
  price preview and explicit confirmation. Never target/infer caste, religion,
  health, political views or other sensitive traits.

9. LEAD MATCHING AND QUALITY
- Match on user-stated job/category, skills, location/radius, availability,
  experience and preferences. Explain match reason and provide opt-out.
- Mask contact details until consent/authorized application. Lead states:
  new, viewed, contacted, qualified, disqualified, duplicate, converted,
  expired, disputed, refunded.
- Fraud controls include deduplication, rate limits, bot detection and
  proportionate verification. No opaque automated rejection.
- Bill only on the disclosed billable event. Provide dispute window and
  configured credit/refund for invalid/duplicate leads.

10. ADMIN CONTROL CENTRE
Provide admin surfaces for monetization overview by Hush/Glow/product/zone;
product catalogue; pricing matrix; minimum spend and fees; campaign queue;
creative moderation; employer verification; lead qualification/export/disputes;
creator/promoter applications and payouts; subscriptions/entitlements;
document rights and takedowns; group/QR limits; payment methods/webhooks;
ledger/invoices/tax exports/refunds/settlements; location hierarchy/radius;
fraud/risk/complaints/appeals; feature flags and emergency kill switches.
Every sensitive change is permission-checked and audited with actor, timestamp,
old/new value and reason. Use maker-checker approval for high-risk changes.

11. USER EXPERIENCE AND DOWNLOADS
Simple flow: choose goal > enter details > choose target/location > set budget
and days > preview > pay > moderation > publish > track. Save drafts. Show
campaign status, spend, days left, leads, invoice, downloads, pause/stop and
support. Build low-bandwidth, low-end Android, accessible and localized flows;
resumable uploads and retry-safe operations.
Offer original/HD or compressed media downloads only where uploader owns or
licenses media and download permissions allow it. Never expose private/
restricted media through universal download. Strip sensitive EXIF location
from public photos by default; scan uploads and enforce storage/codec limits.

12. ADDITIONAL REVENUE STREAMS TO EVALUATE
Admin-toggle candidates: job boosts, qualified hiring leads, local business ads,
sponsored listings, app-install campaigns, creator/promoter commission,
optional vendor boosts, creator subscriptions, lawful digital products,
event/workshop promotion, premium business lead inbox/CRM/analytics, team
seats, group management tools and transparent transaction fees where lawful.
Do not monetize safety, privacy, reporting, blocking, account recovery,
accessibility or users' access to their own data. Avoid pay-to-win ranking.
Validate contribution margin, refunds, fraud, support cost, churn and user harm.

13. INDIA LEGAL, PRIVACY AND TRUST GATES
Obtain qualified Indian legal/tax review for applicable privacy/data protection,
consumer protection, advertising, intermediary, employment/recruitment,
GST/TDS, payment, recurring mandate, copyright and endorsement obligations.
Publish terms, privacy notice, refund/cancellation policy, grievance contact
and takedown/reporting channel. Risk-appropriate advertiser/employer/vendor
verification; minimize KYC collection. Prohibit scams, fake jobs/recruitment
fees, illegal goods/services, impersonation, deceptive claims, malware,
harassment, exploitation and unlawful data sales. Label sponsored content.
Provide consent, purpose limitation, retention/deletion and breach response.
Age-gate and restrict minors as required by law/policy; provide human review
and appeals for consequential decisions.

14. DATA/API AUDIT
Inspect/reuse existing equivalents before migrations. Verify models for
Campaign, Creative, Target, Budget, Delivery, Impression, Click, Install
Attribution, JobPost, JobApplication, Employer, Lead, LeadQualification,
LeadDelivery, LeadExport, CreatorApplication, PromotionAssignment,
CreatorEarning, SubscriptionPlan, Subscription, Entitlement, DigitalProduct,
DocumentAsset, Group, GroupInvite, GroupMember, LocationHierarchy, PricingRule,
PaymentIntent, WebhookEvent, LedgerEntry, Invoice, Refund, Dispute, Payout,
Settlement, ModerationCase, ConsentRecord, AuditEvent and FeatureFlag.
Define ownership, indexes, retention, access, state machine, idempotency and
event versioning. Avoid duplicate schema.

15. REQUIRED ACCEPTANCE TESTS
- Job post: select district/radius, preview price, pay, verify webhook, moderate,
  publish, receive matching application and export authorized leads.
- Duplicate/invalid lead dispute correctly credits/refunds.
- Low-budget video ad: targeting, payment, approval, pause/edit/reconfirm and
  truthful reporting.
- Install funnel distinguishes click/store visit/first open/install and blocks
  fraud.
- Creator application, approval, paid campaign, disclosure, validation and
  payout ledger.
- Subscription purchase, renewal notice, cancellation, refund and expiry.
- Paid document authorization, expiry/revocation and audit.
- 1,000-member group load test, QR expiry/revoke, moderation and consent-safe
  group export.
- Hush/Glow independent toggles and pricing; zone/radius change repricing.
- UPI/QR pending, signed webhook, retry, duplicate callback, refund, chargeback
  and settlement reconciliation.
- Cross-user authorization tests for leads, documents, invoices, campaigns,
  group exports and payouts.
- Accessibility, low bandwidth, upload resume, localization, rate limits,
  privacy deletion, backup/restore, security and admin audit tests.

16. DELIVERY SIZING AND PHASES
MICRO: copy/validation/admin field. SMALL: focused screen/API/report/flag.
MEDIUM: end-to-end workflow across app/API/admin with migration and tests.
LARGE: cross-platform monetization workflow, ledger, moderation and analytics.
XL: payment/settlement platform, ad delivery/matching engine, marketplace or
1,000-member group scale. Split XL into independently deployable milestones.
P0 audit, legal review, ledger, payment verification, refunds, privacy, admin
permissions and kill switches. P1 jobs/applications/basic boosts/leads/export.
P2 local ads/zone targeting/reporting. P3 creator/promoter/vendor campaigns.
P4 subscriptions/digital content. P5 group leads/QR/scale. P6 install
attribution/optimization/premium business tools.

17. CLAUDE EXECUTION COMMAND
First produce:
HUSH_GLOW_MONETIZATION_GAP_AUDIT.md
INDIA_PRICING_AND_ZONE_MATRIX.csv
JOB_AND_LEAD_PRODUCT_SPEC.md
ADS_AND_APP_INSTALL_SPEC.md
CREATOR_PROMOTER_EARNINGS_SPEC.md
SUBSCRIPTIONS_AND_DIGITAL_CONTENT_SPEC.md
GROUPS_AND_GROUP_LEADS_SPEC.md
PAYMENTS_LEDGER_AND_SETTLEMENT_AUDIT.md
ADMIN_MONETIZATION_CONTROL_MATRIX.md
MONETIZATION_TEST_AND_RELEASE_PLAN.md
REVENUE_STREAM_UNIT_ECONOMICS.md
For each feature include current state, evidence, gap, priority, MICRO/SMALL/
MEDIUM/LARGE/XL size, owner, dependencies, acceptance criteria, privacy/
security risks and rollback. Then implement approved gaps in small verified
batches. Do not fabricate payment success, leads, installs, views, reach or
revenue. Do not activate real-money campaigns, payouts, recurring billing,
production targeting or external integrations without explicit owner approval
and successful sandbox tests. Never spend money, send campaigns, alter
production or expose real user data without explicit authorization.
================================================================================
END OF HUSH + GLOW MONETIZATION MODULE
================================================================================

================================================================================
VIBELOOP — ADMIN PROMOTION & REACH CONTROL CENTRE
HUSH + GLOW | SKIPPABLE ADS | MANDATORY NOTICES | MULTI-BRAND PROMOTIONS
================================================================================

PURPOSE
Add a dedicated Admin section to manage platform announcements, paid ads,
brand promotions, sponsored content and notifications across Hush and Glow.
Audit the repository first. Mark every capability VERIFIED COMPLETE, PARTIAL,
MISSING, BROKEN or BLOCKED with evidence from screens, APIs, services, database,
tests and Admin pages. Do not assume a requested capability already exists.

1. DEDICATED ADMIN NAVIGATION
Create a separate top-level "Promotion & Reach Control Centre" with:
- Overview/live status; campaign builder; campaign approval queue.
- Mandatory service notices; skippable ads; brand/partner promotions.
- Hush placement manager; Glow placement manager.
- Feed, reels, stories/status, store, search/discovery and profile placements.
- Push notification manager; in-app toast/banner/inbox manager.
- Brand directory and brand authorization.
- Location/audience targeting; device compatibility and delivery health.
- Reach/impressions/views/skips/clicks/conversions/leads analytics.
- Creative library; billing/budgets; moderation/complaints/appeals.
- Frequency caps, user preferences, audit logs and emergency kill switches.

2. CAMPAIGN TYPES
Admin can create text-only posts, single/multiple images, carousel, video,
vertical short video, reel-style promotion, story/status promotion, feed post,
pinned announcement, store/product/vendor promotion, brand profile promotion,
website URL, deep link, app link, app-install campaign, job/event/offer/service
promotion, push notification, in-app toast, banner, inbox card and future
formats behind feature flags. Each type needs validation, preview, media limits,
CTA/destination checks, accessibility and its own measurement definitions.

3. MANDATORY VS PAID CONTENT — KEEP SEPARATE
A. Essential service/safety/legal notices: security alerts, critical service
changes and legally required notices. Admin may require acknowledgement only
when justified and proportionate.
B. Platform announcements: Hush/Glow updates and product education; broad
eligible delivery may be configured with frequency limits.
C. Commercial ads/brand promotions: always labelled Ad/Sponsored, skippable
where configured, and subject to consent, ad preferences, law and frequency caps.
Never disguise a commercial ad as a system notice. Do not force commercial
advertising to manufacture impressions. Mandatory means eligible/priority
delivery to applicable users, not guaranteed display on every device.

4. SKIPPABLE AD CONTROLS
Per campaign and placement configure skippable ON/OFF, skip delay, creative
duration, format, placement, device eligibility, frequency per user/session/day,
cooldown, suppression after conversion/dismissal/opt-out, category restrictions
and user preview. Non-skippable formats require policy/legal approval, reasonable
duration, clear labels and platform compliance. Never obstruct safety, privacy,
payment, accessibility or account controls.

5. MULTIPLE BRANDS AND PARTNER PROMOTIONS
Admin can create/manage multiple brands, clients, partners and internal brands.
Brand profile includes name, logo, category, verified identity, representatives,
authorized staff, website/social/app links, approved deep links, creative assets,
usage rights, target areas, schedule, budget, approval, payment/invoice and
brand-specific reports. Admin may personally manage a brand campaign, assign
staff, request brand approval or require maker-checker approval. Verify authority
to promote a brand; prevent impersonation, phishing, malware and false
endorsement. Keep each brand's campaigns, billing and analytics separable.

6. CAMPAIGN BUILDER AND EDITING
Flow: choose brand > Hush/Glow/both > objective > placements > text/media/video/
link/app link > audience/location > dates/frequency > budget > device preview >
approval > payment/authorization verification > schedule/publish > reporting.
Admin can draft, preview, schedule, edit, duplicate, hold, pause, resume, withdraw,
archive or delete subject to audit/retention policy. Before republishing, show
all changes and require confirmation. Recalculate price if targeting, dates,
budget or deliverables change; obtain approval/payment difference before running.

7. PLACEMENT CONTROLS
Manage Hush and Glow independently for home/feed, stories/status, reels/video,
search/discovery, store and supported profile/business surfaces. Configure
ON/OFF, accepted campaign formats, app versions, device classes, priority,
rotation, frequency, language, location, dates, fallback creative and inventory.
Protect organic content from excessive ad saturation. Audit actual screens/routes;
do not claim a placement exists until verified.

8. MULTI-DEVICE DELIVERY
Support Android, iOS, mobile web, desktop web and supported desktop clients.
Use responsive creatives and fallbacks. Track app version, rendering errors,
media failures, token health, retries and last sync. Respect offline status,
login/eligibility, OS permission, user opt-out, quiet hours, privacy/location
settings, blocks and muted brands. Push can be disabled, device offline, token
expired, app uninstalled or OS-suppressed: therefore no system can promise every
installed device will display a message. Distinguish attempted, provider
accepted, provider-delivered (if confirmed), in-app rendered and interacted.

9. PUSH NOTIFICATION MANAGER
Compose title/body/image/icon/deep link/CTA/language variants; select Hush/Glow,
audience, location, immediate/scheduled/staged send, priority, expiry/TTL, quiet
hours, test devices, rate limit, exclusions, deduplication and retries. Separate
essential security/service alerts from marketing pushes. Promotional pushes
must respect consent, preferences and applicable Indian requirements. Never
include sensitive personal data in lock-screen text or repeatedly message users
who opted out.

10. TOAST, BANNER AND IN-APP NOTICES
Admin configures toast, persistent banner, modal announcement, inbox card or
badge; placement, duration, dismissibility, CTA, destination, recurrence,
audience, language, device and app version. Provide notification history for
messages users may revisit. Toasts must not interrupt typing, calls, checkout,
safety flows or assistive technology. Avoid UI that impersonates OS warnings.

11. LOCATION AND AUDIENCE
Target all India or selected state, district, city, locality/area, zone, sub-zone
and radius in kilometres. Support language and permitted broad contextual
segments. Allow multiple selected areas and exclusions. Precise device location
only with permission and valid purpose; manual selection always available.
Never infer or target caste, religion, health, political views or other sensitive
traits. Repricing and explicit confirmation are required when a live campaign's
scope changes.

12. REACH, FREQUENCY AND DELIVERY MODE
Offer best-effort reach (no guaranteed impressions) and, only after reliable
measurement/operations validation, contracted delivery with defined eligible
audience, measurement, pacing, make-good/refund and exclusions. Configure global
and per-brand frequency caps, priority and inventory allocation. Do not override
privacy, consent, user preferences, safety or frequency caps. Avoid feed overload.

13. ANALYTICS
Separate eligible audience estimate, targeted accounts/devices, send attempts,
provider accepted, provider delivered (if confirmed), rendered impressions,
unique reach, total impressions, video starts/qualified views/completion, skips,
dismissals, clicks, CTR, destination opens, store visits, first opens, installs
where measurable, conversions, applications, qualified leads and cost/result.
Break down by Hush/Glow, brand, campaign, creative, placement, device, app
version, state, district, zone, language and date. Define attribution window and
deduplication. Filter bots. Never count a send attempt as impression, click as
install, or application as a hire. Provide role-protected CSV/PDF reports.

14. ADMIN PERMISSIONS AND EMERGENCY CONTROLS
Role permissions for create/edit/approve/publish/spend/billing/export/analytics.
Separate creator and approver for high-risk spend. Audit actor, timestamp,
action, old/new values, reason, campaign, approval chain and status. Include
global kill switch plus separate Hush, Glow, brand, placement, campaign and
notification switches. Add budget caps, pacing/fraud alerts, auto-pause,
complaints, appeals, copyright takedown and advertiser verification. No real
broadcast or paid campaign without explicit owner approval.

15. DATA/SERVICE AUDIT
Reuse existing equivalents before migrations. Verify Brand, BrandUser,
BrandVerification, PromotionCampaign, CampaignCreative, CampaignPlacement,
CampaignTarget, CampaignSchedule, CampaignBudget, CampaignApproval,
DeliveryAttempt, Impression, ReachAggregate, VideoView, SkipEvent, ClickEvent,
ConversionEvent, LeadAttribution, PushNotification, PushDelivery, DeviceToken,
InAppNotice, NotificationPreference, FrequencyCap, SuppressionRule, AdConsent,
CampaignInvoice, CampaignSpend, CampaignAuditEvent and FeatureFlag. Define
retention, consent, access policy, event versioning, deduplication and indexes.
Do not retain unnecessary device/location history.

16. ACCEPTANCE TESTS
- Create text, image, carousel, video, reel, story, store, link and app campaigns.
- Create multiple brands, verify authorization, assign staff and separate billing.
- Hush-only, Glow-only and dual-platform delivery work independently.
- Mandatory service notice is distinct from paid ads; skip/dismiss/caps work.
- Test push now/scheduled, opt-out, quiet hours, offline, expired token, retries.
- Toast/banner is accessible and does not interrupt critical user actions.
- State/district/zone/radius targeting and repricing confirmation work.
- Edit/hold/pause/resume/withdraw/archive obey roles and audit history.
- Reach, impressions, skips, views, clicks, conversions and leads are distinct,
  deduplicated and reconciled to source events.
- Android/iOS/web/desktop fallbacks, consent, privacy, link safety, moderation
  and emergency kill switches pass tests.

17. REQUIRED DOCUMENTS
PROMOTION_REACH_CONTROL_CENTRE_SPEC.md
BRAND_AND_PARTNER_PROMOTION_SPEC.md
HUSH_GLOW_PLACEMENT_INVENTORY.md
PUSH_AND_IN_APP_NOTIFICATION_ADMIN_GUIDE.md
MANDATORY_VS_PAID_CAMPAIGN_POLICY.md
CAMPAIGN_DELIVERY_AND_FREQUENCY_RULES.md
REACH_IMPRESSIONS_CONVERSION_METRICS.md
DEVICE_DELIVERY_COMPATIBILITY_MATRIX.csv
PROMOTION_ADMIN_PERMISSION_MATRIX.csv
PROMOTION_CAMPAIGN_TEST_PLAN.md

18. CLAUDE IMPLEMENTATION COMMAND
Audit all requested placements against real screens/routes, APIs, services,
database entities, admin pages and tests. Report evidence and gaps. Implement in
phases: P0 policy/permissions/consent/audit/frequency/kill switches; P1 campaign
builder and creatives; P2 Hush/Glow placements and brands; P3 push/toast manager;
P4 device compatibility and geo-targeting; P5 analytics; P6 contracted delivery
only after measurement validation. Size tasks MICRO/SMALL/MEDIUM/LARGE/XL, use
task claims/file locks, preserve working features and test each batch. Never
fabricate reach or delivery. No production broadcast, real spend or user-data
export without explicit authorization and sandbox validation.

END OF ADMIN PROMOTION & REACH CONTROL CENTRE
================================================================================
