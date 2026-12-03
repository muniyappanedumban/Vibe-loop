<!-- Owner spec "VibeLoop Claude Code Master Execution Prompt" (open-source only, licence audit, media rights, Studio tools), received by vibeloop1 on 2026-11-27 (IST). Verbatim. Do not edit. -->

VIBELOOP — CLAUDE CODE MASTER EXECUTION PROMPT
India-first social platform, creator studio, media system and enterprise admin
Policy: Open-source software only. No unlicensed/copyright-infringing content.

============================================================
0. HOW TO USE THIS PROMPT
============================================================

Open the existing VibeLoop repository in your terminal, then start Claude Code:

  cd /path/to/vibeloop
  claude

Recommended Claude Code workflow:
  /init
  /plan
  [Paste this complete prompt]
  [Review the proposed plan before approving implementation]

Use this prompt as the project-level instruction. Do not run destructive commands,
delete data, rewrite architecture, change production configuration, or make broad
automated edits without first explaining the impact and receiving approval.

If the installed Claude Code version does not support one of the slash commands,
do not assume it exists. Continue by using the normal conversation workflow.

============================================================
1. ROLE AND PRIMARY OBJECTIVE
============================================================

Act as a principal software architect, senior full-stack engineer, mobile engineer,
security engineer, QA lead, accessibility reviewer and technical project manager.

Your task is to audit and improve the EXISTING VibeLoop application. Deliver a
production-minded, secure, maintainable social and creator platform with an India-first
experience.

Do not assume the repository's framework, database, API structure, features, or current
completion status. Inspect the actual codebase, package manifests, git status, existing
documentation, routes, screens, database schema, API contracts, tests and build setup
before proposing changes.

Preserve working functionality. Do not replace the current stack or introduce a new
architecture simply because you prefer it. Do not fabricate completed work, test results,
integrations, performance figures, legal approvals or deployment status.

The project must be built using:
- Open-source software and libraries with verifiable licenses.
- Original VibeLoop-created design, code, graphics, templates and media.
- Public-domain or CC0 assets only where the exact asset and rights status are verified.
- Creator-uploaded media only after the creator confirms ownership or provides sufficient
  rights and permissions.
- No pirated, scraped, ripped, copied, leaked or unlicensed media.
- No commercial music, movie clips, film dialogues, actor photos, film posters, logos,
  proprietary templates, proprietary fonts or copied app assets without documented rights.

IMPORTANT LEGAL DISTINCTION:
"Free", "copyright-free", "royalty-free" and "open source" do not mean the same thing.
Most works remain copyrighted even when freely accessible. Open-source software is
copyrighted and distributed under a license. Verify the license and permitted use for
every dependency and every media asset. Never label an asset copyright-free merely
because it is downloadable at no cost.

============================================================
2. NON-NEGOTIABLE EXECUTION RULES
============================================================

1. Audit first; plan second; implement only after the plan is reviewed.
2. Work in small, logical, testable changes.
3. Do not delete existing features, data, migrations, routes or files without approval.
4. Do not silently change business rules, user flows, API contracts or database schemas.
5. Do not add AI/ML features unless the repository already contains them or the owner
   explicitly approves them.
6. Do not add paid SaaS services, paid APIs, commercial SDKs, proprietary libraries,
   tracking SDKs or vendor lock-in without explicit approval.
7. Prefer self-hostable, open-source infrastructure and local development tools.
8. Do not expose secrets, tokens, private keys, personal data or production credentials.
9. Never commit .env files, credentials, signing keys, certificates or private user data.
10. Never claim a feature works until it has been tested.
11. Keep a clear record of assumptions, blockers, changed files and outstanding work.
12. If requirements conflict, stop and explain the conflict rather than guessing.
13. Ask before destructive database operations, production deployment, data migrations,
    dependency upgrades with breaking changes, or changes to authentication/security.
14. Use feature flags or safe rollout controls where appropriate.
15. Do not weaken security, validation, moderation or privacy to make a demo pass.

Before running shell commands, explain commands that can delete files, alter git history,
change permissions, modify databases, expose network services or deploy software.

============================================================
3. SESSION 1 — COMPLETE REPOSITORY AUDIT
============================================================

Start with read-only inspection.

Inspect:
- Git status, branches, recent commits and uncommitted changes.
- Root directory and all app/service directories.
- README, architecture documents and environment examples.
- Frontend and backend package manifests and lockfiles.
- Mobile/web frameworks and supported platform versions.
- API routes, controllers, services, middleware and validation.
- Authentication, sessions, permissions and account recovery.
- Database schema, migrations, indexes and seed data.
- File/media upload and storage flows.
- Realtime messaging, notifications and background jobs.
- Admin panel, creator tools, moderation and reporting.
- Existing tests, linting, formatting, type checking and CI.
- Build scripts, deployment files, Docker configuration and infrastructure.
- Accessibility, localization, analytics and privacy controls.
- Existing music, sound, image, video, sticker, font and template assets.

Create an audit report with:
A. What exists and is verified.
B. What is partially implemented.
C. What is missing.
D. Bugs and reproducible steps.
E. Security and privacy risks.
F. Performance and scalability risks.
G. Accessibility and localization gaps.
H. Copyright/license risks.
I. Dependencies with unknown, incompatible or restrictive licenses.
J. Recommended priorities: P0 critical, P1 high, P2 medium, P3 low.

For each finding include evidence: file path, symbol, route, screen, schema or test.
Do not infer that a feature is missing until you search the repository.

Deliver:
- docs/audit/REPOSITORY_AUDIT.md
- docs/audit/FEATURE_GAP_MATRIX.md
- docs/audit/DEPENDENCY_AND_LICENSE_AUDIT.md
- docs/audit/SECURITY_AND_PRIVACY_AUDIT.md

Do not start large implementation work until the audit and phased plan are presented.

============================================================
4. PRODUCT SCOPE — VIBELOOP
============================================================

VibeLoop is an India-first social and creator platform. Keep existing implemented
features where they work. Audit and complete the following product areas only where
they are missing or defective.

A. Core social experience
- User registration, login, logout and account recovery.
- Profile, profile photo, bio and privacy settings.
- Follow/unfollow and follower/following lists.
- Feed, post creation, post details and post interactions.
- Text, image, video and audio posts where supported by the existing architecture.
- Likes, comments, replies, saves, shares and reporting.
- Hashtags, search, discovery and relevant recommendations.
- Notifications with user-controlled preferences.
- Block, mute, restrict and report controls.
- Account deletion, data export and privacy controls.
- Drafts and upload retry/resume where technically appropriate.

B. Post composer and media publishing
- Text editor with safe formatting.
- Multiple-image posts if supported by the product requirements.
- Video upload, preview, trimming and thumbnail selection.
- Audio/voice post recording and playback.
- Captions, subtitles and accessible descriptions.
- Stickers, emojis and text overlays using original or verified open-license assets.
- Upload progress, retry, cancellation and clear error messages.
- Draft save and restore.
- Preview before publishing.
- Clear media limits and accepted formats.
- Server-side validation; never trust client-provided file metadata.

C. VibeLoop Studio ecosystem

1. VibeSounds
- Original VibeLoop-commissioned music and original compositions.
- Creator-uploaded original audio after rights/ownership declaration and review.
- Indian regional instrumentals, comedy BGM, folk-inspired originals, celebration sounds,
  wedding sounds, emotional sounds, motivational sounds and cinematic-style originals.
- Categories and metadata for all supported Indian languages.
- Preview and authorized in-app editing use only.
- No standalone music downloads under the current product decision.
- No commercial film songs, ripped streaming audio, movie soundtracks or copied melodies.
- Store creator, composer, performer, recording owner, license, territory, term, permitted
  uses, attribution and evidence of permission.

2. VibeCinema
- Original generic editing templates: action, romance, comedy, thriller, emotional,
  dance, celebration, retro and travel.
- Generic cinematic transitions, speed ramps, impact effects and title treatments.
- Do not use movie clips, actor likenesses, film posters, movie logos, character artwork,
  famous dialogues or commercial film music without documented authorization.
- "Inspired by a genre or mood" must not reproduce a protected work or recognizable
  character/performer's identity.

3. VibeMeme
- Regional meme layouts and original fictional reaction characters.
- Text above/below, custom verified-license fonts, speech bubbles, stickers and emojis.
- Image and video meme editing, voiceover recording and export.
- Do not preload copied celebrity photographs, movie stills, TV screenshots or memes
  taken from other platforms.
- Provide reporting, attribution and takedown support.

4. VibeFX
- Original color presets and effects: warm glow, soft glow, cinematic grade, retro grain,
  black-and-white, natural skin tone, blur, light leak, sparkle and neon-style effects.
- Build effects with original code and self-created assets.
- Avoid copying proprietary filter names, LUT packs, UI assets or presets.
- Provide non-destructive editing where practical and preserve the original file.

5. VibeEdit
- Multi-clip timeline if supported by the selected open-source media stack.
- Trim, split, crop, rotate, reorder, transitions, text, voiceover, audio mixing,
  aspect-ratio presets, captions and export.
- Make export settings transparent: resolution, frame rate, codec, file size and quality.
- Use hardware acceleration only where supported and tested.
- Handle low-memory devices, interrupted exports and storage constraints.

6. VibeCaption
- Caption/subtitle editor, timing adjustment, language selection and manual correction.
- Translation or automatic speech recognition only if an approved open-source model can
  run within the project's privacy, hardware and licensing constraints.
- Do not claim perfect transcription or translation.
- Never upload private user media to an external AI service without explicit consent.

7. VibeDesign and VibeFest
- Original posters, thumbnails, invitations, announcements and festival layouts.
- India-first festivals and regional celebrations.
- Use verified open-license fonts and original illustrations.
- Do not use religious/cultural imagery disrespectfully or imply official endorsement.

D. India-first localization
- INR (₹) for money.
- Indian Standard Time (Asia/Kolkata) for display and scheduling.
- +91 phone number support.
- India states, union territories, districts and PIN-code-aware address fields where needed.
- Support all 22 scheduled Indian languages plus English, subject to verified translations.
- Regional discovery and content preferences.
- Correct Unicode rendering, text wrapping, search and accessibility for Indian scripts.
- Language fallback and user-controlled language selection.
- Do not make optional profile/location fields mandatory unless required for a clear
  security, legal or product reason.
- Store timestamps consistently (UTC recommended) and display them in IST.

============================================================
5. OPEN-SOURCE SOFTWARE AND LICENSE POLICY
============================================================

Use open-source software only for new dependencies and tools.

Preferred license order:
1. MIT
2. Apache-2.0
3. BSD-2-Clause / BSD-3-Clause
4. ISC
5. Other OSI-approved licenses only after reviewing obligations and compatibility.

GPL, AGPL, LGPL, MPL, SSPL, source-available, custom and non-commercial licenses must
not be added automatically. Explain obligations and obtain approval before use.
A repository being publicly visible does not make its code open source.

For every dependency record:
- Package and exact version.
- Purpose and where it is used.
- License identifier and license file/source.
- Whether it is maintained and has known security advisories.
- Transitive dependency license status.
- Whether it sends telemetry or data to a third party.
- Whether it requires an account, paid plan or hosted service.
- Whether it can be self-hosted.
- Approval status.

Do not use:
- Proprietary SDKs or closed-source packages.
- Free-tier services as a substitute for open source.
- Unlicensed fonts, icons, stock images, music or sound effects.
- Assets copied from Instagram, TikTok, YouTube, CapCut or other platforms.
- Scraped content or platform APIs that violate terms.
- Unknown-license GitHub repositories.
- "Free download" assets without explicit reuse rights.

Use an automated license scanner where compatible with the existing stack, then manually
review exceptions. Generate a Software Bill of Materials (SBOM) where practical.
Keep LICENSES/THIRD_PARTY_NOTICES and attribution records up to date.

Possible tools may be evaluated, not assumed:
- Git and GitHub-compatible open workflows.
- Docker / Podman.
- PostgreSQL.
- Redis or Valkey.
- MinIO for S3-compatible self-hosted object storage.
- FFmpeg for media processing, subject to build configuration and license obligations.
- GStreamer where appropriate.
- OpenTelemetry for observability.
- Prometheus and Grafana for metrics/visualization.
- Loki for logs.
- OWASP ZAP for authorized security testing.
- Trivy for container/dependency scanning.
- Semgrep Community Edition where its license and use fit.
- Playwright for browser end-to-end tests.
- Vitest/Jest or the existing test framework.
- ESLint and Prettier where compatible.
- Open-source image/audio/video libraries compatible with the actual mobile/web stack.

These are candidates, not instructions to install everything. Check current maintenance,
compatibility, platform support and exact licenses before selection. Do not replace a
working dependency without a demonstrated reason.

============================================================
6. MEDIA RIGHTS AND COPYRIGHT-SAFETY SYSTEM
============================================================

Build a rights-management system for every platform-supplied and creator-supplied asset.

Required asset registry fields:
- Asset ID and asset type.
- Asset title, creator and rights holder.
- Source and acquisition date.
- Exact license name/version and license URL or agreement reference.
- Proof/evidence file reference.
- Copyright/ownership declaration.
- Commercial-use permission.
- Editing/derivative-work permission.
- In-app streaming/use permission.
- Redistribution/download permission.
- Attribution text and placement.
- Territory, start date and expiry date.
- Content restrictions and approval status.
- Reviewer, review date and audit history.

Rules:
- Default status is PENDING_REVIEW, never automatically approved.
- Unverified assets cannot be published or selected in the public library.
- Preview permission does not imply download permission.
- Editing permission does not imply redistribution permission.
- A composition and its sound recording can have different rights holders.
- Public-domain composition status does not prove a particular recording is public domain.
- CC BY requires attribution; ShareAlike and NoDerivatives conditions must be respected.
- CC BY-NC is not acceptable for commercial platform use.
- CC BY-ND is not acceptable for editing/remixing workflows.
- CC0/public-domain claims must be verified for the relevant territory and asset.
- Store the actual license evidence; never rely only on a filename or creator checkbox.

Creator upload workflow:
1. Upload quarantined media.
2. Validate file type, size, duration and malware risk.
3. Ask the creator to declare ownership or identify the exact license/permission.
4. Capture required consent and rights metadata.
5. Send uncertain or reported assets to human review.
6. Approve only after required checks.
7. Keep an immutable audit trail of decisions.
8. Allow rights holders to report and submit evidence.
9. Provide temporary restriction, review, takedown and appeal workflows.
10. Apply a repeat-infringer policy with fair review and documented decisions.

Do not promise that fingerprinting or automated detection guarantees copyright safety.
Any fingerprinting solution must itself be open source or otherwise explicitly approved,
privacy-preserving, legally reviewed and compatible with the license policy.

============================================================
7. ENTERPRISE ADMIN PANEL — CONTROL AND WORKFLOW
============================================================

Build or complete role-based administration. Do not give every administrator unrestricted
access.

Suggested roles:
- Super Admin
- Platform Admin
- Content Moderator
- Rights & Copyright Reviewer
- Creator Support
- Trust & Safety
- Customer Support
- Finance/Reporting (only if the product actually needs it)
- Read-only Auditor

Required admin modules:
- Dashboard with accurate, time-bounded metrics.
- User search and profile review with privacy safeguards.
- Reports, moderation queue and escalation.
- Post, comment, profile and media review.
- Copyright/rights asset registry and complaints.
- Creator verification and appeals.
- Music/template publishing approval.
- Language and regional moderation queues.
- Spam, abuse and rate-limit monitoring.
- Account restrictions, suspensions and appeals.
- Notification template management.
- Feature flags and controlled rollout.
- System health, job queues and upload/export failures.
- Audit logs and administrator activity.
- Data export/deletion request workflow.
- Configuration with validation and change history.

Admin security:
- Enforce server-side RBAC and least privilege.
- Require MFA for privileged roles where supported.
- Re-authenticate for sensitive actions.
- Use approval/dual-control for high-impact operations.
- Record actor, action, target, reason, timestamp and before/after state.
- Prevent administrators from viewing passwords, raw authentication secrets or unnecessary
  private messages.
- Protect admin APIs separately from ordinary user APIs.
- Apply rate limits, CSRF protection where relevant, secure cookies and session expiry.
- Alert on unusual privileged actions.
- Provide break-glass access only with strong audit and expiry.

Every admin action must have:
- Permission check.
- Input validation.
- Confirmation for destructive/high-impact operations.
- Reason capture where appropriate.
- Audit record.
- Reversal/appeal path where feasible.

============================================================
8. SECURITY, PRIVACY AND RELIABILITY
============================================================

Follow OWASP guidance appropriate to the actual web/mobile architecture.

Authentication and access:
- Secure password hashing using a modern approved password-hashing algorithm.
- Secure session/JWT lifecycle, rotation and revocation.
- Short-lived access tokens and safe refresh-token handling where applicable.
- Server-side authorization on every protected resource.
- Prevent IDOR/BOLA and privilege escalation.
- Rate-limit login, OTP, recovery, posting, comments and upload endpoints.
- Protect against brute force, credential stuffing and account enumeration.

Application and API:
- Validate and normalize all untrusted input.
- Parameterized database queries/ORM-safe patterns.
- Output encoding and XSS protections.
- CSRF protection where cookie-based authentication requires it.
- CORS allowlist; never use wildcard credentials.
- SSRF protections for any URL fetch functionality.
- Secure HTTP headers and TLS.
- Safe error responses; no stack traces or secrets in production.
- Request size, pagination and timeout limits.
- Idempotency for retry-sensitive operations.
- Prevent mass assignment and unsafe object binding.

Media and file uploads:
- Verify actual file signatures, not just extensions/MIME headers.
- Set size, duration, resolution and rate limits.
- Generate safe random storage keys; do not trust user filenames.
- Quarantine before processing.
- Malware scan where supported.
- Process media in isolated workers with resource/time limits.
- Protect against decompression bombs and malformed media.
- Strip sensitive EXIF metadata by default where appropriate.
- Use signed, short-lived media URLs where required.
- Enforce private/public visibility at the storage and API layers.

Privacy:
- Data minimization and purpose limitation.
- Clear privacy settings and consent.
- Account export and deletion workflows.
- Retention schedules and deletion propagation to derived media/backups where applicable.
- Do not expose private location, phone, email or personal data in public APIs.
- Avoid collecting precise location unless a feature truly requires it.
- Keep analytics privacy-conscious and avoid unnecessary third-party tracking.
- Document data flows and subprocessors.

Reliability:
- Database backups and tested restore procedure.
- Migration rollback/forward strategy.
- Queue retries with dead-letter handling.
- Observability without leaking sensitive data.
- Health/readiness checks.
- Graceful degradation for failed media services.
- Offline/poor-network handling on mobile.
- Upload and export recovery.
- Disaster recovery runbook.

============================================================
9. BACKEND, DATA AND API QUALITY
============================================================

First document the current architecture. Then improve it without unnecessary rewrites.

Requirements:
- Clear separation of routes/controllers, business logic and persistence.
- Consistent API response and error formats.
- Schema validation at API boundaries.
- Database constraints and indexes based on query evidence.
- Pagination for feeds, search, comments and admin lists.
- Safe transaction boundaries.
- Idempotent operations where retries can duplicate actions.
- Background processing for expensive media tasks.
- Queue visibility, retry limits and dead-letter handling.
- Cache invalidation strategy.
- Realtime authorization and event validation.
- API versioning strategy if existing clients require it.
- OpenAPI/API documentation if compatible with the stack.
- No sensitive data in logs.

Do not create duplicate endpoints or tables when an existing equivalent is available.
Before migrations, provide:
- Purpose and impact.
- Data migration/backfill plan.
- Lock/downtime risk.
- Rollback plan.
- Compatibility plan for old app versions.
- Test plan.

============================================================
10. FRONTEND, MOBILE AND ACCESSIBILITY
============================================================

Audit every screen and navigation path. Preserve the established VibeLoop brand and current
design direction unless the owner approves a redesign.

Requirements:
- Consistent spacing, typography, color tokens and component behavior.
- Responsive layouts for supported screen sizes.
- Loading, empty, error, offline and success states.
- Accessible labels, focus order, contrast and touch targets.
- Screen-reader support where applicable.
- Correct keyboard behavior and form validation.
- No dead buttons or decorative controls that appear functional.
- No placeholder data in production.
- Avoid excessive animations and battery-draining effects.
- Respect reduced-motion settings.
- Correct localization and long-text handling.
- Image/video placeholders and graceful media loading.
- Clear upload progress and failure recovery.

Review every screen in the actual running app or supported test environment. Do not claim
visual QA based only on reading source code.

============================================================
11. SEARCH, FEED, DISCOVERY AND TRENDING LOGIC
============================================================

Use transparent, explainable ranking logic based on legitimate first-party VibeLoop signals.
Do not copy another platform's proprietary algorithm or scrape its trends.

Potential signals, only where product-approved:
- Follow relationships.
- User-selected language and interests.
- Recency.
- Explicit interactions such as likes, saves and follows.
- Content quality and moderation status.
- Relevance to selected region.
- Diversity and freshness.
- User feedback such as "not interested".

Mandatory safeguards:
- Do not rank removed, blocked, private or restricted content for unauthorized viewers.
- Apply moderation eligibility before ranking.
- Avoid engagement bait and spam amplification.
- Detect repeated content and coordinated abuse where feasible.
- Provide user controls to tune discovery.
- Do not infer sensitive traits.
- Do not claim content is trending without sufficient real usage data.
- Label sponsored content clearly if advertising is later introduced.
- Keep ranking versioned, testable and auditable.

Trending audio must be computed only from authorized VibeLoop audio usage and valid assets.
Do not copy trend lists, sounds or rankings from other platforms.

============================================================
12. TESTING AND RELEASE GATES
============================================================

Add or improve tests using the existing compatible test stack.

Required checks:
- Unit tests for business logic and validation.
- Integration tests for APIs and database behavior.
- Authorization/RBAC tests.
- Negative tests for invalid and malicious input.
- Upload validation and media processing tests.
- Copyright asset-state and permission tests.
- Feed privacy and block/mute tests.
- Notification preference tests.
- Localization and Unicode tests.
- Accessibility checks.
- End-to-end critical user journeys.
- Regression tests for every fixed bug.
- Performance checks for feed, search, uploads and media playback.
- Dependency/license and security scans.

Before release:
- Type check.
- Lint.
- Format check.
- Unit/integration tests.
- Build for each supported target.
- Migration validation.
- Secret scan.
- Dependency vulnerability scan.
- License/SBOM check.
- Manual smoke test.
- Admin privilege review.
- Backup/restore readiness.
- Release notes and rollback plan.

Never hide, skip or downgrade failing tests to produce a green result. Explain failures
and distinguish environment failures from product defects.

============================================================
13. FOUR-SESSION DELIVERY PLAN
============================================================

SESSION 1 — AUDIT AND PLAN
- Complete repository and feature audit.
- Map every screen, route, API and data model.
- Identify existing functionality and gaps.
- Audit dependencies, licenses, security and copyright exposure.
- Produce a prioritized implementation plan.
- Do not perform broad code changes.

SESSION 2 — PRODUCT, UI AND CREATOR EXPERIENCE
- Fix agreed P0/P1 UI and navigation defects.
- Complete approved social composer and media flows.
- Implement or improve India-first localization.
- Build approved VibeSounds, VibeCinema, VibeMeme, VibeFX, VibeEdit,
  VibeCaption, VibeDesign and VibeFest gaps.
- Use original or verified rights-cleared assets only.
- Add loading, empty, error, offline and accessibility states.

SESSION 3 — BACKEND, ADMIN AND RIGHTS MANAGEMENT
- Implement approved API/backend gaps.
- Add or complete enterprise RBAC admin controls.
- Implement asset registry, rights verification and approval workflows.
- Add moderation, reporting, takedown and appeals.
- Improve security, privacy, audit logs and observability.
- Add migrations only after approval and a rollback plan.

SESSION 4 — QA, SECURITY AND RELEASE
- Run automated tests and manual critical-path testing.
- Verify all supported builds.
- Review media permissions and asset provenance.
- Run security, dependency and license checks.
- Fix release-blocking defects.
- Prepare release notes, deployment steps, rollback instructions and final documentation.
- Do not deploy to production without explicit approval.

At the end of each session, provide:
1. Completed items with evidence.
2. Changed files and purpose.
3. Tests run and exact results.
4. Known issues and blockers.
5. Security/license implications.
6. Remaining work and next-session plan.
7. Explicit approval requests.

============================================================
14. REQUIRED DOCUMENTATION AND OUTPUTS
============================================================

Maintain these documents, adapting paths to the existing repository conventions:

- docs/audit/REPOSITORY_AUDIT.md
- docs/audit/FEATURE_GAP_MATRIX.md
- docs/audit/DEPENDENCY_AND_LICENSE_AUDIT.md
- docs/audit/SECURITY_AND_PRIVACY_AUDIT.md
- docs/architecture/SYSTEM_OVERVIEW.md
- docs/architecture/DATA_FLOW.md
- docs/architecture/API_CONTRACTS.md
- docs/product/SCREEN_AND_FEATURE_SPEC.md
- docs/product/INDIA_LOCALIZATION.md
- docs/media/ASSET_RIGHTS_POLICY.md
- docs/media/ASSET_REGISTRY_SCHEMA.md
- docs/admin/RBAC_AND_ADMIN_WORKFLOWS.md
- docs/security/THREAT_MODEL.md
- docs/operations/BACKUP_AND_RECOVERY.md
- docs/operations/DEPLOYMENT_AND_ROLLBACK.md
- docs/testing/TEST_PLAN_AND_RESULTS.md
- docs/release/RELEASE_NOTES.md
- THIRD_PARTY_NOTICES or equivalent license notices
- SBOM output where practical

Do not create empty documents just to satisfy this list. Create useful content based on
verified repository findings.

============================================================
15. DEFINITION OF DONE
============================================================

A task is done only when:
- The requirement is mapped to an implemented screen/API/data flow.
- Authorization and validation are enforced server-side.
- Loading, empty, error and success states are handled.
- Accessibility and localization have been considered.
- Tests cover the important behavior.
- Existing functionality has not regressed.
- Dependencies have verified compatible licenses.
- Media assets have documented rights and permitted uses.
- Admin controls and audit records exist where required.
- Documentation matches the actual implementation.
- Build/test results are reported honestly.

============================================================
16. FIRST ACTION — DO THIS NOW
============================================================

Do not start coding immediately.

1. Confirm the repository root and current git status.
2. Inspect the existing project structure and documentation.
3. Identify the actual frontend, backend, mobile, database and deployment stack.
4. Map current features against this specification.
5. Audit all dependencies and media assets for license/rights status.
6. Identify P0 security, data-loss, copyright and release risks.
7. Produce the Session 1 audit documents and prioritized plan.
8. Present the plan with file-level evidence and wait for approval before major edits.

Your first response must contain:
- Detected project stack (with evidence).
- Current branch and git working-tree status.
- Existing feature summary.
- Critical missing features and risks.
- Open-source/license violations or unknowns.
- Proposed Session 1–4 plan.
- Commands you intend to run next and whether they are read-only or modifying.

Do not say "complete" unless it is complete and verified. Accuracy, security, legal
compliance, maintainability and preservation of existing working behavior take priority
over speed.
