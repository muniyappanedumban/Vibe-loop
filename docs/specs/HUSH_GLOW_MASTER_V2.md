<!-- Owner spec "VibeLoop | Hush + Glow Master Implementation Specification V2.0", received by vibeloop1 on 2026-11-27 (IST). Verbatim; only the uniform four-space indent of the source file was removed. Part I overrides the two appendices. Do not edit. -->

VIBELOOP | HUSH + GLOW
MASTER IMPLEMENTATION SPECIFICATION V2.0
India-first | Mobile + Web + Admin | 27 November 2026

PART I — V2 REQUIREMENTS AND OVERRIDES
======================================================================
01. IMPLEMENTATION CONTRACT
This single file contains the V2 requirements followed by both original specifications in full, preserving existing scope and proposed prices. V2 takes precedence where conflicts exist. Do not duplicate modules, tables, payments or screens. Audit the actual repository, map requirements to existing code, identify dependencies and obtain approval for unresolved architecture, cost and legal decisions. No mock production results. This is a specification, not evidence of implementation. Use existing stack; avoid unnecessary AI/ML and paid integrations. Security and statutory safeguards cannot be disabled by ordinary feature flags.

02. ONE ACCOUNT, FOUR DISTINCT EXPERIENCES
Free registration; verified email/mobile, unique @ID, personal profile and optional professional profile. Login or registration offers General, Individual Professional or Office/Organisation mode, then HUSH, GLOW or both. Remember last choice; do not ask repeatedly. Switch mode/platform without reauthentication unless risk or privilege changes. HUSH General: chats, calls, groups, QR scanner, files, contacts. GLOW General: feed, reels, stories, discovery, followers, communities, QR scanner. HUSH Professional: secure business inbox, work groups, leads, jobs, meetings, files. GLOW Professional: company pages, professional feed, jobs, campaigns, leads, analytics. Organisation workspace adds departments, authorised seats, HR, billing and audit. Personal and work identities, contacts, visibility and notifications remain separately scoped. Company verification is evidence-based, not purchased status.

03. QUICK CREATE AND REUSABLE FORMS
Universal Create button: Group / Lead / Job / Meeting / Post / Ad / App Install / Share Files. Show only required fields initially; advanced settings collapsed. Prefill from selected profile, organisation and saved preferences. Select HUSH / GLOW / BOTH once. One canonical object with platform-specific presentation, shared assets and separate placement permissions. Save draft automatically; preview, edit, duplicate, reuse template, submit, track and resubmit rejected versions without retyping. One order with itemised fees, one payment; no charge for retries. Material edits require moderation and price difference confirmation; no automatic new charge. Free actions skip payment. Show status, actionable errors and retry. Provide multilingual labels, accessibility, low bandwidth mode and clear progress.

04. QR GROUP FACTORY — NORMAL AND PROFESSIONAL
Create group in one screen: name, optional photo, purpose, normal/professional, HUSH/GLOW/BOTH, visibility, membership approval, expiry. Default private HUSH; public Glow requires explicit selection. Generate one QR and deep link immediately for free eligible groups; paid groups activate after verified payment and approval. BOTH creates linked HUSH private conversation and GLOW community from one canonical group; joining public community never grants private chat access automatically. QR opens preview, sign-in/install if needed, consent and join/request; preserve invitation after install where supported. No forced install for ordinary web lead submission. QR modes: join, request access, lead form, meeting attendance, file access; distinct scoped tokens, expiry, revocation, rotation, optional single use, rate limits. No PII or authentication secret in QR. Batch invite selected contacts/@IDs, import authorised roster with consent, invite links, approval queue; never silently add strangers or scrape address books. One person may be added by authorised owner with invitation acceptance. Group dashboard shows membership, pending requests, QR scans, leads, files, calls, permissions and expiry.

05. GROUPS WITHIN GROUPS AND CONTROL
Parent community with nested rooms for departments, projects, topics, interviews and announcements; create multiple rooms in one action using names/templates. Explicit room membership; parent membership does not grant confidential room access. Prevent cycles; configurable depth, member count, room count and storage quotas. Owner, co-admin, moderator, speaker, contributor, viewer and guest. Per-room/per-person permissions: read, speak, voice/video call, post, reply, react, share text/emoji/stickers/photos/videos/audio/files/contacts, invite, download, forward, pin, edit, delete own, moderate others, manage QR, create rooms. Presets: admin only, everyone, selected people, read-only, request-to-speak. Admin can grant or revoke live permissions; server and call service enforce immediately. Kick removes membership, disconnects live sessions, revokes tokens and pending invites; block prevents rejoin until authorised reversal. Removal from parent revokes inherited child access. Owner transfer requires acceptance and step-up authentication. Deletion for everyone removes server-accessible content subject to retention and cannot erase copies already saved. Group owners cannot access unrelated private conversations.

06. TEMPORARY GROUP / INSTANT CLOSE
Create one-time event, interview, project, file-drop or lead group with end time or explicit completion trigger. On completion: stop new messages/joins, revoke QR and file grants, disconnect calls, close linked rooms and show completion receipt. Owner may select auto-close after confirmed meeting end or campaign completion; payment alone must not destroy an active group. Offer archive or scheduled purge; immediate access revocation, asynchronous physical deletion including backup lifecycle, with disclosed retention and legal holds. Preserve required financial records, consent and authorised official records separately. Warn before irreversible deletion. Never delete another person's independent copy or evidence under legal hold.

07. ONE FORM LEAD ENGINE — GENERAL AND PROFESSIONAL
Normal templates: event RSVP, community interest, local service enquiry, customer feedback, creator interest, group registration. Professional templates: hiring, IT project, freelance, client/vendor enquiry, business meeting, app promotion. One reusable form builder with name, purpose, selected fields, optional questions, location, consent, expiry, target count/budget, platform and group selection. Autofill permitted profile fields; respondent reviews and submits once. Attach one form to many authorised groups and Glow posts, Hush chats, QR posters, web link and company page in one action. Each placement has attribution ID; one response ID and dedupe across platforms. Batch-create linked groups and form from same wizard; optionally invite consenting respondents to selected groups after submission. Never turn all group members into leads. Contact fields optional unless necessary; consent names recipient, purpose and retention; separate marketing opt-in. Dashboard: views, scans, starts, submissions, valid/invalid/duplicate, consent, source, location match, contact status, conversion, remaining entitlement. Bulk select, assign, export authorised CSV/XLSX/PDF, revoke access, dispute, replacement/refund. Free submission; creator/buyer pays only disclosed service fees. No guaranteed lead supply. General leads must not be used for harassment or unsolicited bulk messages.

08. MEDIA AND LARGE FILE TRANSFER
Normal maximum 4 GB per file or folder-transfer package; professional maximum 100 GB per file or folder-transfer package, subject to verified entitlement, quota, infrastructure and cost approval. Define GB as decimal bytes. Admin may lower limits by account/platform/zone; never silently truncate. Share text, emoji, contacts with permission, photos, original/Ultra HD photos and videos, audio, voice notes, documents, ZIP and entire folders. Folder manifest preserves safe relative paths; optional ZIP packaging, streaming archive creation, no loading whole 100 GB into memory. Support multipart resumable upload, pause/resume, checksum, retries, progress, cancellation, background transfer where OS permits, encrypted transport/storage, signed URLs, short-lived grants, range downloads, quota reservations, malware quarantine and cleanup. Validate archive traversal, decompression bombs, nested archives and file types; encrypted unscannable archives follow explicit restricted policy. Original quality option preserves source; no fake upscaling claims. Preview thumbnails, adaptive video streaming, full-length video, trim/crop/rotate, filters, captions, mute, cover, original vs compressed selection; non-destructive editing. File metadata privacy controls. Cost dashboard tracks storage, egress, transcoding and calls; large-file rollout gated by measured capacity and pricing.

09. SECURE VIEW / THREE VIEW MODE
Sender chooses normal, view once, view three times, time-limited or download allowed. Three-view mode counts three successful authorised viewing sessions per recipient across devices, atomically; retries within same session do not consume extra views. Expire access after limit; no download/forward in restricted mode, short-lived streaming grants, visible recipient watermark and access log. Android secure-window controls and supported iOS capture detection/obscuring; web limitations clearly shown. Screenshot prevention cannot be guaranteed on iOS/web or against external cameras; do not market as impossible to copy. Restrict highly sensitive content to supported clients if required. No administrator bypass of private content or view limits without lawful, disclosed authority. E2EE private messaging where supported by reviewed protocol; server scanning of plaintext conflicts with E2EE, so define separate managed professional sharing mode and disclosed client-side safety/reporting options. No custom cryptography.

10. CALLS AND OFFICIAL MEETINGS
One-to-one and group voice/video, mute, camera switch, speaker, screen share where supported, hand raise, chat, lobby, host admission, remove participant, speaker/share permissions, reconnect, network adaptation and call history. Use existing RTC or approved WebRTC architecture with TURN/SFU capacity; not zero-cost at scale. Normal calls free within configured fair-use limits. Professional meetings only for legitimate IT, office, business, recruitment and interviews; no paid dating/personal meetings. Create agenda, participants, date/time IST, duration, mode, location/link, attachments, fee, consent, acceptance and confirmation. Payment before paid confirmation; decline/expiry triggers disclosed refund/credit. Candidates never pay for basic applications or employer interviews. Official meeting ID, attendance, minutes, action items, interview feedback, completion and authorised export. Recording off by default; explicit participant consent and visible indicator. Optional temporary linked group closes on completion.

11. SIX-DIGIT SECURITY AND DEVICE APPROVAL
Use cryptographically random six-digit short-lived single-use codes for scoped group admission or sensitive content grants; owner issues code for intended recipient, server verifies recipient and scope, owner approves pending request. Rate limit, hash stored codes, expire and revoke; never publish reusable codes in group chat. Login codes are separate and must NEVER be shared with group admins or support. Two-factor authentication via supported authenticator/passkey and verified fallback; six-digit OTP where appropriate. New device login requests approval from trusted primary device with device details and time; deny/revoke, session list, remote logout, recovery codes, secure recovery if primary device lost. Step-up for payment, exports, owner transfer and admin changes. No bypass through web or QR. Audit failed attempts and notify user of suspicious login.

12. WALLET / SERVICE CREDITS — INDIA
Default to optional non-transferable prepaid credits for VibeLoop's own eligible services, subject to legal and store-policy review. UI: balance, add funds, choose amount, checkout, verified receipt, transaction history, available/reserved balance, refund status. INR integer paise, immutable double-entry ledger, idempotent webhooks, reconciliation, atomic reservation/debit/release, no negative balance. UPI/cards/net banking through approved provider where allowed; use required app-store billing for eligible digital goods. One payment for combined HUSH/GLOW order; show budget, fee, tax and total. Credits are liabilities until earned; separate ad spend, taxes, creator payouts and revenue. No peer-to-peer transfers, cash-out, merchant payments or general commercial wallet unless licensed/authorised partner and legal approval support those functions. Do not label ordinary credits escrow. Admin controls top-up limits, eligible services, refunds, freezes, risk rules and reconciliation; dual approval for financial adjustments, never arbitrary balance editing. Suggested fees in appendices are proposals, not approved prices.

13. ONE-FORM ADS / INSTALLS / REACH
Campaign wizard: objective (reach, followers, engagement, video, leads, jobs, app installs, business), platform, profile, creative image/video, headline/caption, CTA, destination, audience, location, language, duration, budget, preview, policy and checkout. Save reusable campaign template, creative library and audience preset; edit and resubmit same campaign ID with version history. One payment, immediate activation only after server payment verification and required moderation; otherwise show pending. Pause/resume/stop, schedule, frequency caps, spend cap, remaining budget and refund rules. No guaranteed followers/reach/installations; no fake engagement. Track real impressions, unique reach, clicks, qualified leads, follows and supported attributed installs separately; store clicks are not installs. Use approved app links, attribution and anti-fraud; no device fingerprinting without lawful basis. Hush ads only in designated discovery/business surfaces, not private messages or calls; no private-chat targeting. Glow sponsored placements clearly labelled. No forced installation or deceptive CTA.

14. HARD LOCATION LOCK AND AUDIENCE RULES
India > state/UT > district > city > locality > zone/subzone > PIN or approved radius/polygon. Admin maintains versioned boundaries and location pricing. Advertiser selects included/excluded areas and permitted audience criteria; preview eligible audience estimate. Server evaluates every paid impression, notification, recommendation and campaign landing eligibility against approved zone and audience. No automatic expansion or fallback outside zone; unknown, stale or insufficiently precise location fails closed for strict campaigns. Approximate/manual location cannot establish exact physical presence; label targeting basis and require suitable consented location evidence for strict mode. Recheck on location change and invalidate cached eligibility. External shares may expose link/creative beyond control; protected landing blocks ineligible access, never promise control over screenshots or external copies. No protected-trait discrimination; jobs use lawful role-relevant criteria. Admin can disable campaign per zone, reject misleading images/captions, restrict categories and enforce language/content policy. Organic posts remain separate unless explicitly zone-restricted. No precise coordinates exposed to advertisers.

15. JOBS — SEPARATE PROFESSIONAL WORKSPACE
Normal user may browse/apply free via explicit professional profile opt-in; job posting requires eligible verified recruiter or individual professional. Company dashboard separate from social feed: create job, saved template, bulk vacancies, applicant pipeline, shortlist, interview, offer, hired, close, reports. One form with title, category, skills, salary, experience, vacancies, work mode, location, deadline, screening and platform. Hush private job distribution; Glow public listing; shared application ID. Candidate consent, resume, one-tap apply, status, withdrawal, report. Employer pays applicable posting/interview fees; no candidate interview charge. Fake jobs, misleading salaries and unauthorised data sales prohibited. Full categories and proposed fee schedules retained below.

16. PROFILE, HELP AND LOCATION INSTRUCTIONS
Separate Hush profile: @ID, privacy, devices, groups, contacts, blocked users, file permissions, calls, help. Glow profile: public bio, posts/reels, followers, visibility, creator/business tools, ads, help. Professional profile: skills, portfolio, verification, jobs, meetings, leads, invoices. Company profile: legal identity, departments, team, authorised contacts, verification. Admin CMS publishes versioned instructions, onboarding, FAQs, terms, safety notices and support by platform, mode, language, state/district/zone and app version. Preview and schedule; fallback to national instructions. Support: in-app ticket, category, attachments, reference ID, status, escalation, appeal, grievance and emergency guidance. Admin-configured verified Hush support email, Glow support email, professional support and grievance contact; do not invent addresses. Hide unconfigured channels; publish real contact details before launch. No support agent asks for OTP or password.

17. SCREEN AND WEB PANEL INVENTORY
Mobile common: splash, login, account selector, OTP/2FA, trusted-device approval, profile switch, permissions, notifications, search, QR scanner, create wizard, checkout, credits, receipt, help, privacy, report/block, data rights. Hush normal: inbox, chat, calls, group list/detail, nested rooms, member roles, QR, file manager, secure viewer, media editor, temporary group close. Glow normal: feed, explore, reels, stories, composer, public profile, followers, community, campaign preview. Hush professional: work inbox, organisation switch, secure files, jobs, applicants, meetings, lead forms, lead inbox, group factory, reports. Glow professional: business home, company page, jobs, professional feed, campaign manager, audience/zone editor, creative library, lead dashboard, analytics, billing. Web: distinct Hush and Glow login landing pages and separate general/professional routes; shared secure identity service, no duplicate credentials. Organisation web: dashboard, teams, jobs, ATS, meetings, leads, campaigns, files, invoices, settings. Responsive desktop/mobile, keyboard accessibility, clear empty/loading/error states. Server-side rendering for public permitted pages, metadata and SEO; private pages authenticated, no public caching/indexing, no sensitive hydration data. Server authorisation on every request; CSRF, CSP, secure cookies, session rotation, tenant isolation. Admin can independently enable web/app/platform/mode/routes, maintenance/read-only mode, minimum version, rollout and emergency kill switches. Keep support, refunds and statutory rights accessible during shutdown.

18. ADMIN CONTROL MATRIX
Every module has scoped feature flag by platform, account type, app/web, organisation, geography, version and rollout cohort. Controls: enable/disable, read-only, pause new creation, approve/reject, suspend, quotas, prices, eligibility, schedule, moderation, export, retention and notification. Separate panels for identity, verification, groups/rooms/QR, calls, media, secure views, jobs, meetings, leads/forms, ads/installs, zone maps, profiles, CMS, support, credits/payments, taxes/refunds, creator payouts, analytics, security and audit. Admin sees operational metadata by default, not private message plaintext. Least privilege, MFA, dual approval for high-risk financial/privacy actions, reason, before/after, actor, timestamp, rollback, immutable audit. Flag precedence: safety/legal deny > emergency deny > scoped deny > entitlement > allow. Backend enforcement, not merely hidden buttons. Define effect on existing paid orders and refunds before disabling. No toggle disables essential security, consent or accounting.

19. SAFETY AND ILLEGAL ACTIVITY
Report/block across profiles, groups, jobs, ads, calls and files. Risk-based review, immediate restriction for credible urgent threats, evidence preservation under lawful policy, proportional warning/suspension/ban, appeal and reinstatement review. Prohibit scams, malware, exploitation, harassment, illegal services, fake jobs/leads/installs, copyright abuse and unauthorised personal data sharing. Protect minors, age-appropriate defaults, restricted advertising and contact controls. India legal review: applicable DPDP requirements, IT/intermediary obligations, grievance processes, consumer protection, GST, RBI/payment rules, app-store policies and recruitment rules; verify current applicability before launch. No claim of certified compliance. Retention schedule, deletion requests, breach response and access audit.

20. UNIQUE LOW-FRICTION FEATURES
QR Group Factory: create linked communities and rooms in one action. OneForm Relay: one consented form across multiple placements. ZoneLock: fail-closed paid delivery. ThreeView Vault: per-recipient secure-view quota. Finish & Close: revoke temporary workspace access after completion. Permission Spotlight: temporarily grant speaking/sharing to selected participant and auto-expire. Campaign Resume: edit rejected campaign without rebuilding. Work Switch: distinct personal and professional views under one identity. Transfer Passport: resumable large-file manifest and checksum receipt. Consent Receipt: respondent sees exactly what was shared and with whom. All names proposed; verify naming conflicts before branding.

21. TECHNICAL CONTRACT AND RELEASE TESTS
Reuse existing backend and database; add canonical group, room, membership, role grant, QR token, form/version, placement, response/consent, campaign/version, zone/version, impression eligibility, file/manifest/upload part, access grant/view session, device/session/challenge, meeting/attendance, order/payment/ledger, feature flag and audit entities only if missing. Unique constraints and tenant keys; transactions for quotas, payment and membership; outbox for reliable events; background workers for scans, transcodes, expiry and deletion; observability and alerts. API contracts must define authentication, permissions, idempotency, validation, pagination, errors and rate limits. Test cross-tenant access, both-platform dedupe, QR replay/expiry, kick during call, nested-room leakage, concurrent three-view requests, 4/100 GB boundaries, interrupted upload, malicious ZIP, new device rejection, OTP brute force, duplicate webhook, credit race, zone boundary/unknown location, campaign edit, consent withdrawal, group closure, feature flag enforcement on API/web, refund and SSR cache leakage. Load test realistic concurrency and bandwidth; cost model before large files/calls rollout. Backup restore, migration rollback, incident runbook, accessibility and mobile store builds. Release phases: audit; identity/admin flags; QR/groups/forms; media/calls; professional jobs/meetings; payments; ads/zone/attribution; web/SSR; security/load/QA. Paid features require approved pricing and legal review; no release with unresolved critical defects.

22. ACCEPTANCE AND DECISION REGISTER
Claude Code must deliver screen inventory, requirement traceability, architecture, API/database plan, role matrix, feature-flag matrix, payment reconciliation, tests and evidence. Open decisions: actual support emails, infrastructure capacity and cost, retention periods, approved payment provider/store billing, wallet licensing if expanded, precise location evidence policy, call capacity, E2EE vs managed file mode, prices and quotas. Do not invent values. V2 specifies requested target limits, not verified production capacity. Preserve both original documents below; their duplicated requirements are reference inputs, not instructions to implement twice.

======================================================================
APPENDIX A — ORIGINAL MASTER SPECIFICATION (PRESERVED)
======================================================================
VIBELOOP (HUSH + GLOW)
MASTER CLAUDE CODE IMPLEMENTATION COMMAND
INDIA-FIRST SOCIAL, BUSINESS, RECRUITMENT, ADVERTISING, LEADS AND CREATOR MONETISATION PLATFORM
VERSION: MASTER CONSOLIDATED SPECIFICATION
DATE: 27 NOVEMBER 2026

======================================================================
0. PRIMARY COMMAND TO CLAUDE CODE
======================================================================

You are acting as a principal product architect, senior full-stack engineer,
mobile engineer, backend engineer, database architect, security engineer,
QA lead and technical delivery lead.

Your task is to inspect the EXISTING VibeLoop repository and implement the
complete requirements in this document across both Hush and Glow.

IMPORTANT WORKING RULES

1. Inspect the real repository before changing anything.
2. Do not assume that a screen, API, database table or feature exists.
3. Do not replace working functionality with mock screens or dummy data.
4. Do not remove, rename or break existing features without explicit approval.
5. Do not invent successful payment, install, lead, view, reach or payout results.
6. Do not use fake analytics or hardcoded production data.
7. Do not expose secrets, API keys, payment credentials or personal information.
8. Do not introduce unapproved technologies or rewrite the whole application.
9. Reuse the existing approved architecture wherever it is sound.
10. Identify the actual existing framework, backend, database, storage, payment
    provider, deployment and build process from repository evidence.
11. If the repository differs from assumptions in this specification, document
    the difference and recommend the smallest safe implementation.
12. Do not silently make product, pricing, legal or financial decisions.
13. All prices, commissions, fees, minimums, limits and tax settings must be
    configurable by authorised administrators.
14. Do not activate a paid service until payment is verified server-side and
    required moderation/verification checks have passed.
15. Every important feature must work end-to-end: mobile UI, API, database,
    admin controls, payment, notifications, analytics, tests and audit history.
16. Before finalising any paid post, campaign, job, promotion, subscription,
    paid document or paid group feature, show a complete order confirmation
    screen. The customer must explicitly confirm the details and total amount.
17. Payment must be collected before publication or activation, except where
    a separately approved invoice/credit contract is configured for verified
    enterprise customers.
18. Never claim that a feature is complete until code, tests and evidence
    confirm it.
19. Build in phases. Do not attempt a risky all-at-once rewrite.
20. Keep a CHANGELOG, implementation checklist, migration notes and test report.

FIRST EXECUTION:
- Inspect repository structure and git status.
- Identify mobile apps, admin application, backend, database and integrations.
- Identify existing Hush and Glow app boundaries.
- Identify current user/vendor/admin roles and authentication.
- Identify payment integration and webhook implementation.
- Identify media upload, storage and download implementation.
- Identify existing feed, chat, groups, jobs, posts and notifications.
- Run existing tests/builds where possible.
- Produce a gap analysis mapping every requirement below to:
  EXISTING / PARTIAL / MISSING / BROKEN / NEEDS PRODUCT DECISION.
- Do not begin destructive changes before presenting the gap report.
- Then implement approved phases in dependency order.

======================================================================
1. PRODUCT VISION AND PLATFORM SEPARATION
======================================================================

VibeLoop has two connected but independently monetisable platforms.

A. GLOW
Public and discovery-oriented social platform:
- Public profiles and business profiles.
- Text, image, video and audio posts.
- Short videos, reels and promotional videos.
- Feed, explore, search, hashtags and discovery.
- Creator pages and creator subscriptions.
- Jobs and company recruitment posts.
- Business advertisements and sponsored content.
- App-install promotion.
- Business and creator marketplace.
- Public groups and communities.
- Events and local promotions.
- Paid digital content where permitted.
- Business Suite and analytics.

B. HUSH
Private and communication-oriented platform:
- One-to-one messaging.
- Private and business conversations.
- Group chats and communities.
- Group creation and QR invitations.
- Job sharing and application communication.
- Lead sharing with permission.
- Business inbox and enquiries.
- Document and media sharing.
- Paid access to authorised documents/content.
- Secure file access and download controls.
- Subscription and business communication features.
- Group management and announcements.

C. SHARED SERVICES
- Identity and authentication.
- User, vendor, company and recruiter verification.
- Payment gateway.
- Double-entry financial ledger.
- Pricing and tax engine.
- Campaign engine.
- Location and audience targeting.
- Lead management.
- Subscription and entitlement engine.
- Creator marketplace.
- Media storage and CDN.
- Notification service.
- Moderation and safety.
- Fraud prevention.
- Analytics and reporting.
- Admin RBAC and audit logs.

D. SEPARATE MONETISATION
Every eligible feature must support:
- Hush only.
- Glow only.
- Hush and Glow together.
- Independent Hush price.
- Independent Glow price.
- Separate campaign reports.
- Separate subscription plans.
- Separate revenue reporting.
- Combined checkout with clear itemised platform charges.
- No accidental duplicate charge for shared work or shared assets.

Admin must be able to enable, disable, pause, restrict or change each platform
and each monetisation module independently.

======================================================================
2. USER TYPES AND ROLE MANAGEMENT
======================================================================

Support these account types:

1. Individual user.
2. Creator.
3. Freelancer.
4. Job seeker.
5. Recruiter.
6. Company/employer.
7. Small business.
8. Vendor/merchant.
9. Service provider.
10. Gig worker.
11. Delivery partner.
12. Driver/transport partner.
13. Promoter/influencer.
14. Event organiser.
15. Group owner.
16. Group moderator.
17. Business team member.
18. Support agent.
19. Content moderator.
20. Finance operator.
21. Advertising operator.
22. Recruitment operator.
23. Lead operations operator.
24. Admin.
25. Super Admin.

Use role-based and permission-based access control. One person may hold
multiple roles, but each role must have separately controlled permissions.

Company accounts must support:
- Legal/company name.
- Display/business name.
- Company type.
- Registration details where applicable.
- Official email and phone.
- Website.
- Business address.
- State, district, city and PIN code.
- Authorised representative.
- Verification status.
- Company logo and profile.
- Multiple recruiters and team members.
- Team role and permissions.
- Hiring history.
- Job posts.
- Applicants.
- Interview schedules.
- Hiring analytics.
- Billing and invoices.

Never treat a self-entered company name as proof that the company is genuine.

======================================================================
3. COMPLETE JOB AND HIRING MARKETPLACE
======================================================================

Build a full recruitment system for individuals, startups, SMEs, large
companies, vendors, agencies, recruiters and verified employers.

3.1 JOB CATEGORIES

A. Corporate and office:
- HR and recruitment.
- Administration.
- Receptionist.
- Office assistant.
- Accountant.
- Finance.
- Operations.
- Management.
- Customer support.
- Sales.
- Marketing.
- Business development.
- Data entry.
- Legal and compliance roles.

B. IT and technology:
- Software developer.
- Mobile developer.
- Web developer.
- Backend developer.
- Frontend developer.
- Full-stack developer.
- QA and testing.
- UI/UX designer.
- DevOps.
- Cloud engineer.
- Cybersecurity.
- Data analyst.
- Data engineer.
- AI/ML roles.
- Technical support.
- Product and project roles.

C. Food and hospitality:
- Chef.
- Cook.
- Kitchen assistant.
- Waiter.
- Restaurant manager.
- Cashier.
- Hotel staff.
- Bakery staff.
- Catering staff.
- Food preparation.

D. Delivery and logistics:
- Food delivery.
- Parcel delivery.
- Courier.
- Warehouse.
- Picker/packer.
- Logistics coordinator.
- Delivery supervisor.
- Fleet operations.

E. Transport:
- Bike rider.
- Auto driver.
- Cab driver.
- Commercial driver.
- Vehicle operator.
- Transport coordinator.

F. Retail and local business:
- Shop assistant.
- Cashier.
- Salesperson.
- Store manager.
- Stock assistant.
- Field sales.
- Customer relationship staff.

G. Gig and flexible work:
- Part-time.
- Full-time.
- Freelance.
- Contract.
- Temporary.
- Daily wage.
- Shift work.
- Work from home.
- Remote.
- Hybrid.
- On-site.
- Task-based assignments.
- Project-based work.

H. Other:
- Education and tutoring.
- Healthcare roles subject to applicable professional requirements.
- Construction and trades.
- Manufacturing.
- Repair and maintenance.
- Domestic and local services, subject to applicable law.
- Real estate and property-related professional roles.
- Consulting and specialist services.

Do not classify property rental listings as jobs. Give property listings a
separate marketplace category with its own safety and verification rules.

3.2 JOB POSTING FLOW

Employer/recruiter:
1. Select "Post a Job".
2. Select Individual Recruiter, Company, Vendor or Recruitment Agency.
3. Select Hush, Glow or Both.
4. Select job category and subcategory.
5. Enter job title.
6. Enter clear job description and responsibilities.
7. Enter required skills and qualifications.
8. Enter experience range.
9. Enter salary/pay range and payment frequency.
10. Specify full-time, part-time, freelance, contract, gig or temporary.
11. Specify remote, hybrid or on-site.
12. Specify shift and working days.
13. Specify number of vacancies.
14. Specify joining date and application deadline.
15. Specify benefits, if any.
16. Specify employer/company details.
17. Choose workplace location and eligible candidate radius.
18. Configure screening questions.
19. Choose application method.
20. Choose free or paid listing if enabled by admin.
21. Select campaign visibility, duration and promotion options.
22. Preview the entire job post.
23. Show all fees, taxes, credits and total payable.
24. Require explicit final confirmation.
25. Collect payment before publication for paid services.
26. Verify payment on the server.
27. Run automated job/company/fraud checks.
28. Send suspicious cases to manual review.
29. Publish only when approved.
30. Notify eligible candidates.
31. Receive applications and manage candidates.
32. Close, pause, edit or renew the job according to policy.

3.3 EMPLOYER AND COMPANY HIRING DASHBOARD

Build a complete hiring workspace:
- Create company profile.
- Verify company.
- Add recruiter/team members.
- Assign hiring permissions.
- Create multiple job vacancies.
- Duplicate an existing job as a draft.
- Save drafts.
- Preview job post.
- Pay and publish.
- Pause or close job.
- Extend job duration.
- Edit job.
- Republish edited job after showing changes and new price.
- Manage applications.
- Search/filter applicants.
- View permitted applicant profiles.
- Shortlist.
- Reject with appropriate status.
- Contact applicants with consent.
- Schedule interviews.
- Add interview notes with access controls.
- Record assessment results.
- Make an offer.
- Mark hired.
- Mark position filled.
- Export permitted recruitment reports.
- View hiring analytics.
- Download invoices and payment history.
- Raise a dispute or report suspicious applicants.

3.4 CANDIDATE APPLICATION EXPERIENCE

Make applying easy and mobile-first:
- One-tap apply where the candidate profile already contains required details.
- Guided application form.
- Resume/CV upload.
- Portfolio upload/link.
- Skills.
- Education.
- Work experience.
- Current district/city.
- Preferred work location.
- Expected salary.
- Availability/joining date.
- Work mode preference.
- Category-specific questions.
- Consent notice explaining what is shared with the employer.
- Review answers before final submit.
- Application confirmation.
- Application status tracking.
- Withdraw application.
- Report job.
- Block/report recruiter.

Do not require Aadhaar, bank details, caste, religion or unrelated sensitive
information for ordinary job applications. Collect legally necessary
information only at the appropriate stage and with clear purpose.

3.5 APPLICATION TRACKING SYSTEM

Statuses:
- Draft.
- Submitted.
- Received.
- Under review.
- Shortlisted.
- Assessment requested.
- Interview scheduled.
- Interview completed.
- Offer made.
- Hired.
- Rejected.
- Withdrawn.
- Closed.

Maintain timestamps and audit events for every status transition.

3.6 RECRUITMENT SAFETY

- Verify employer and recruiter identity proportionately.
- Detect fake companies and copied job posts.
- Prohibit job scams and misleading salary claims.
- Prohibit recruitment fees charged to job seekers where unlawful or
  deceptive.
- Display employer verification status accurately.
- Report and block functionality.
- Grievance process.
- Review suspicious jobs.
- Keep an audit trail.
- Do not guarantee a job or candidate selection.
- Do not sell candidate contact details without informed consent.
- Do not use protected characteristics for discriminatory job targeting.

======================================================================
4. LEAD GENERATION AND LEAD MARKETPLACE
======================================================================

Build a separate lead system for:
- Job applications.
- Gig workers.
- Delivery workers.
- Drivers.
- Vendors.
- Restaurants.
- Local businesses.
- Customer enquiries.
- Freelancers.
- IT professionals.
- Office recruitment.
- Service providers.
- Events.
- Business enquiries.
- Other admin-approved categories.

4.1 LEAD TYPES

- Individual lead.
- Selected leads.
- Bulk lead package.
- Campaign leads.
- Job applicant leads.
- Vendor enquiry leads.
- Group-originated leads where each person has consented.
- Location-based leads.
- Category-based leads.
- Recurring campaign leads.

4.2 LEAD PURCHASE FLOW

1. Buyer selects lead category.
2. Selects Hush, Glow or Both.
3. Selects target location.
4. Selects district/state/city/area/zone/subzone/PIN/radius.
5. Selects skills, work type or business requirements.
6. Defines qualification filters.
7. Selects number of leads or budget.
8. Sees estimated eligible audience, clearly labelled as estimate.
9. Sees price, taxes and service fees.
10. Reviews permitted data fields and purpose.
11. Confirms order.
12. Pays before access/delivery.
13. Payment verified server-side.
14. Eligible leads are matched.
15. Buyer receives lead access within purchased entitlement.
16. Buyer sees delivery status and remaining credits.
17. Buyer can export only authorised records.
18. Buyer can dispute invalid or duplicate leads under published rules.

4.3 LEAD PACKAGES

Admin-configurable:
- Single lead.
- 10 leads.
- 25 leads.
- 50 leads.
- 100 leads.
- Custom quantity.
- Recurring campaign.
- Group lead package.
- Business enquiry package.
- Job applicant package.

Prices, minimums, expiry and validity must be editable by admin.

Do not promise a fixed number of leads unless the platform can actually
deliver that quantity under the defined eligibility criteria. If supply is
not guaranteed, sell a budget/credit entitlement with transparent delivery
terms and refund rules.

4.4 LEAD QUALITY

- Duplicate detection.
- Invalid phone/email checks.
- Consent verification.
- Spam detection.
- Bot detection.
- Category match.
- Location match.
- Qualification match.
- Freshness timestamp.
- Lead source and campaign ID.
- Lead delivery history.
- Dispute handling.
- Credit/refund adjustment rules.
- Fraud and abuse monitoring.

Do not charge a buyer again for the same lead unless a clearly disclosed,
separate permitted product is being purchased.

4.5 LEAD EXPORT

Formats:
- XLSX.
- CSV.
- PDF.

Include only fields the person has consented to share and the buyer is
authorised to access:
- Lead ID.
- Name where permitted.
- Contact details where permitted.
- Application/enquiry date.
- Category.
- Skills/requirements.
- District/area at appropriate precision.
- Source campaign.
- Status.
- Consent/access record.

Add:
- Export history.
- Watermarking where appropriate.
- Download limits.
- Expiring secure links.
- Access logs.
- Role restrictions.
- Export reason.
- Data retention and deletion controls.

Do not expose exact GPS location or private group messages in lead exports.

======================================================================
5. LOCATION AND AUDIENCE TARGETING ENGINE — INDIA FIRST
======================================================================

Support geographic hierarchy:
- India.
- State/Union Territory.
- District.
- City.
- Metro area.
- PIN code.
- Locality.
- Zone.
- Subzone.
- Custom radius in kilometres.

5.1 TARGETING CONTROLS

Allow admin-configured radius options such as:
- 1 km.
- 2 km.
- 5 km.
- 10 km.
- 15 km.
- 25 km.
- 50 km.
- Custom radius.

5.2 AUDIENCE MATCHING

Use lawful, relevant and permitted criteria:
- Job category.
- Skills.
- Education where relevant.
- Experience.
- Profession.
- Work type.
- Language preference.
- User-selected interests.
- Selected location.
- Radius.
- Age eligibility where legally necessary.
- App/device compatibility for install campaigns where permitted.
- Content preferences and engagement where allowed.

Do not use religion, caste, ethnicity, political beliefs, health data or
other protected/sensitive characteristics to exclude or exploit people.

5.3 LOCATION PRIVACY

- Ask permission before accessing device location.
- Explain why location is required.
- Allow manual location selection.
- Use approximate location by default where possible.
- Do not reveal precise GPS coordinates to advertisers or lead buyers.
- Provide location permission controls.
- Allow users to change or revoke permissions.
- Keep location data only as long as necessary.
- Apply retention and deletion policies.
- Never claim exact targeting if only approximate location is available.

5.4 LOCATION PRICING

Admin can configure separate rates by:
- State.
- District.
- Metro.
- City.
- Zone.
- Subzone.
- PIN code.
- Radius.
- Campaign objective.
- Duration.
- Audience size/competition where defensible.

Show pricing before payment. Do not silently change a price after user
confirmation. Recalculate and request confirmation if the campaign is edited.

======================================================================
6. ADVERTISING PLATFORM — META ALTERNATIVE
======================================================================

Build a self-service ad manager for businesses, creators, vendors,
recruiters and approved advertisers.

6.1 CAMPAIGN OBJECTIVES

- Brand awareness.
- Reach.
- Engagement.
- Video views.
- Website visits.
- App installs.
- Registration completion.
- Lead generation.
- Job applications.
- Business promotion.
- Vendor promotion.
- Creator promotion.
- Event promotion.
- Group growth.
- Product/service promotion.

6.2 AD CREATION

- Select Hush, Glow or Both.
- Campaign name.
- Objective.
- Upload image/video.
- Add headline.
- Add description.
- Add CTA.
- Add website/app-store destination.
- Select audience.
- Select geography/radius.
- Select language.
- Select eligible age range where lawful.
- Set schedule.
- Set daily budget.
- Set lifetime budget.
- Set frequency/delivery limits.
- Preview each placement.
- Review policy.
- Show estimate and uncertainty.
- Show platform fee, budget, taxes and total.
- Require explicit final confirmation.
- Collect payment.
- Verify payment.
- Moderate.
- Activate campaign.

6.3 BUDGET CONTROLS

Admin-configurable:
- Minimum daily budget.
- Minimum total campaign spend.
- Maximum budget.
- Minimum duration.
- Maximum duration.
- Platform fee.
- Tax settings.
- Campaign objective rates.
- Location rates.
- Promotional offers.
- Refund rules.

Keep advertising spend separate from platform revenue and creator payouts.

6.4 AD REPORTS

- Impressions.
- Reach, with clear definition.
- Frequency.
- Clicks.
- CTR.
- Video starts and completed views.
- Engagement.
- Landing page visits where measurable.
- Leads.
- Valid attributed installs.
- Registrations.
- Conversion rate.
- Cost per result.
- Spend.
- Remaining budget.
- Delivery status.
- Rejected/invalid traffic.

Never fabricate or guarantee reach, views, conversions, leads or installs.

6.5 AD MODERATION

- Copyright checks.
- Prohibited content checks.
- Misleading claims checks.
- Scam detection.
- Landing page checks.
- Advertiser verification.
- Manual review escalation.
- Appeal process.
- Campaign suspension.
- Refund/credit policy.
- Audit logs.

======================================================================
7. APP-INSTALL CAMPAIGNS
======================================================================

Support campaigns for approved Android and iOS applications:
- VibeLoop user app.
- Vendor app.
- Driver/partner app.
- Other approved business apps.

Track, where technically supported:
- Impressions.
- Clicks.
- Store listing visits.
- First opens.
- Attributed installs.
- Registration completion.
- Active usage events where consented and permitted.
- Cost per attributed install.
- Fraudulent or duplicate events.

Use valid attribution integrations, signed events and server-side validation.
A click is not an install. Do not pay for or report fake installs.
Do not guarantee installation volume. Clearly explain attribution limitations.

======================================================================
8. CREATOR AND PAID PROMOTER MARKETPLACE
======================================================================

Businesses can create promotional assignments:
- Promotional video.
- Product demo.
- Local business visit.
- Event promotion.
- Brand awareness.
- Short-form content.
- Photo campaign.
- Approved review/testimonial campaign.

Business creates brief:
- Campaign objective.
- Product/service.
- Location.
- Target audience.
- Required creator category.
- Deliverables.
- Video/image format.
- Duration.
- Submission deadline.
- Usage rights.
- Disclosure requirements.
- Fixed reward or approved payment terms.
- Maximum budget.

Business confirms and pays before activation.

Creator workflow:
- Browse eligible assignments.
- Apply.
- Submit portfolio.
- Accept terms.
- Create original content.
- Submit deliverable.
- Receive review/approval.
- Correct rejected work where agreed.
- Receive payment after verified completion.

Use payment-provider-supported settlement or legally reviewed payout
structure. Do not call a normal wallet or payment holding account "escrow"
unless legally authorised.

Require advertising/sponsorship disclosures. Prohibit fake testimonials,
undisclosed paid endorsements and copyright infringement.

======================================================================
9. SUBSCRIPTIONS AND EXCLUSIVE CONTENT
======================================================================

Support independent Hush and Glow subscription plans.

Plan types:
- Individual.
- Creator.
- Business.
- Vendor.
- Recruiter.
- Group/community.
- Professional.

Possible features:
- Advanced profile tools.
- Additional permitted storage.
- Advanced analytics.
- Business tools.
- Hiring tools.
- Lead management tools.
- Team seats.
- Creator membership.
- Subscriber-only posts.
- Subscriber-only videos.
- Subscriber-only audio.
- Paid communities.
- Exclusive educational/professional content.
- Advanced privacy and organisation tools.

Subscription engine:
- Monthly/annual plans.
- Trial only if admin enables.
- Renewal date.
- Payment method.
- Renewal reminders.
- Failed payment handling.
- Grace period.
- Cancellation.
- Refund.
- Entitlement start/end.
- Upgrade/downgrade.
- Invoice.
- Revenue sharing.
- Creator/vendor payout.
- Tax records.

Display total price and renewal terms before payment. Obtain required consent
for recurring payments and comply with payment-provider and RBI requirements.

CONTENT SAFETY:
- No pornography or prohibited adult content.
- No sexual exploitation.
- No illegal content or services.
- No trafficking or abuse.
- No scams or fraudulent financial schemes.
- Age-appropriate controls.
- Additional minor protections.
- Risk-based age assurance where required.
- Reporting and moderation.
- No monetisation of prohibited content.

Do not treat an "18+" checkbox as complete age compliance.

======================================================================
10. PAID DOCUMENTS, FILES AND HD DOWNLOADS
======================================================================

Support authorised:
- PDF.
- DOC/DOCX.
- XLS/XLSX.
- PPT/PPTX.
- JPG/JPEG.
- PNG.
- MP4.
- MOV.
- MP3.
- WAV.
- ZIP only with security scanning and policy approval.

Use cases:
- Corporate documents.
- Training resources.
- Educational content.
- Business presentations.
- Reports.
- Professional templates.
- Vendor catalogues.
- Recruitment documents.
- Legal documents shared with authorised recipients.
- Creator content.
- Paid digital products.

Sharing options:
- Free access.
- Paid individual access.
- Paid group access with member consent.
- Subscription access.
- Time-limited access.
- Paid download.
- HD download when original file quality permits.
- Business distribution.

Workflow:
Uploader selects file.
Uploader confirms rights/ownership.
Uploader chooses audience and platform.
Uploader selects preview/download permissions.
Uploader sets price if enabled.
Platform displays applicable fees.
Uploader reviews.
Uploader pays applicable publishing/service fee.
Platform scans and moderates.
Content is published after approval.
Recipient sees preview and terms.
Recipient pays where required.
Access is granted.
Download and access are logged.

Controls:
- Encryption in transit and at rest.
- Malware scanning.
- File type validation.
- File size limits.
- Signed expiring download links.
- Access revocation.
- Watermarks where appropriate.
- Download history.
- Copyright complaint.
- Retention and deletion.
- Role-based access.

Do not promise that a downloaded file cannot be copied. Do not permit
unauthorised sharing of confidential or personal documents.

Separate platform publishing fee from creator-set content price and
transaction commission.

======================================================================
11. GROUPS, COMMUNITIES AND QR INVITATIONS
======================================================================

Allow groups on Hush and Glow.

Default standard group maximum: 1,000 members, configurable by admin.
Use a separate design for broadcast channels or larger communities if
required; do not exceed infrastructure limits without load testing.

Group categories:
- Jobs.
- Gig workers.
- Delivery partners.
- Drivers.
- Restaurants.
- Vendors.
- IT professionals.
- Office professionals.
- Local businesses.
- Education.
- Events.
- Organisations.
- Professional communities.
- Local area communities.

Features:
- Create group.
- Group name and description.
- Group image.
- Public/private.
- Invite link.
- QR invite.
- QR expiry.
- Membership approval.
- Admin/moderator roles.
- Member permissions.
- Pinned announcements.
- Group rules.
- Text/image/audio/video/document sharing.
- Search.
- Report/block.
- Remove member.
- Mute.
- Slow mode/rate limits.
- Anti-spam.
- Membership audit.
- Group analytics.
- Paid group tools where enabled.

Group lead sharing:
- Individual leads.
- Selected leads.
- Group-originated enquiries.
- Job applicants.
- Vendor enquiries.
- Gig worker enquiries.

A group member is not automatically a lead. Obtain clear, specific consent
before sharing personal details with group owners, recruiters or businesses.
Never export private messages or all group member details by default.

======================================================================
12. USER AND CREATOR EARNING OPPORTUNITIES
======================================================================

Provide legitimate earning opportunities:
- Creator brand promotions.
- Paid subscriptions.
- Digital products.
- Approved courses/resources.
- Freelance assignments.
- Local content creation.
- Affiliate referrals.
- Event ticketing.
- Professional services.
- Community management.
- Sponsored challenges.
- Approved business tasks.

Earnings dashboard:
- Gross earnings.
- Platform fee.
- Applicable taxes/withholding.
- Refunds.
- Disputes.
- Pending earnings.
- Approved earnings.
- Available payout.
- Payout history.
- Campaign details.
- Subscription revenue.
- Invoice/statement.

Require KYC, tax information and payout verification where legally required.
Do not guarantee income.
Do not pay for fake likes, fake views, spam invitations or fraudulent installs.
Do not implement pyramid schemes or recruitment-based chain commissions.

======================================================================
13. ADDITIONAL REVENUE STREAMS
======================================================================

Admin may enable:
- Verified business profiles.
- Job posting packages.
- Featured job listings.
- Recruitment subscriptions.
- Lead marketplace.
- Business advertisements.
- App-install campaigns.
- Creator marketplace commission.
- Creator subscriptions.
- Paid digital products.
- Paid documents.
- Event listings.
- Ticketing service fees.
- Business Suite subscription.
- CRM subscription.
- Advanced analytics.
- Team seats.
- Group management tools.
- Premium storage.
- Approved API access.
- Affiliate commissions.
- Brand campaigns.
- Vendor storefront tools.
- Business enquiry tools.

Do not introduce hidden fees. Every charge must be visible before confirmation.

======================================================================
14. INDIA-FIRST PAYMENT AND FINANCIAL SYSTEM
======================================================================

Support payment methods offered by the integrated authorised provider:
- UPI intent.
- UPI QR.
- Supported UPI applications.
- Debit card.
- Credit card.
- Net banking.
- Approved recurring payment methods.

Do not assume every payment method is supported by every gateway or account.

Payment flow:
1. User selects service.
2. Server calculates price.
3. Show base price.
4. Show platform fee.
5. Show campaign spend/content price as applicable.
6. Show GST/tax.
7. Show gateway charges only where permitted and disclosed.
8. Show discounts/credits.
9. Show final total.
10. User reviews all details.
11. User explicitly confirms.
12. Server creates payment order.
13. Provider processes payment.
14. Server verifies signed webhook/status.
15. Server records ledger entries.
16. Server activates entitlement or queues approval.
17. Generate receipt/invoice.
18. Notify user.

Never trust a client-side success message or screenshot.

14.1 FINAL CONFIRMATION REQUIREMENT

Before payment, show:
- Service name.
- Hush/Glow selection.
- Job/campaign/content title.
- Target audience.
- Location and radius.
- Duration.
- Quantity/lead entitlement.
- Daily and total budget.
- Platform fee.
- Creator/vendor amount where applicable.
- Taxes.
- Discounts.
- Final payable amount.
- Refund/cancellation terms.
- Renewal terms where applicable.
- Consent and policy acknowledgements.

Require an explicit "Confirm and Pay" action. If any paid detail changes
after confirmation, recalculate and obtain confirmation again.

14.2 FINANCIAL LEDGER

Use immutable double-entry accounting.
Record:
- Transaction ID.
- User/business ID.
- Platform.
- Service.
- Campaign/job/content ID.
- Gross amount.
- Tax.
- Gateway fee.
- Platform revenue.
- Creator/vendor payable.
- Refund.
- Chargeback.
- Settlement.
- Timestamp.
- Reconciliation status.

No direct balance editing. Corrections must be reversal/adjustment entries
with authorised approval and audit trail.

14.3 PAYOUTS

- Verify recipient identity and bank/UPI payout details.
- Apply KYC and tax requirements.
- Show payout calculation.
- Show platform commission.
- Show deductions and withholding where applicable.
- Payout status.
- Failed payout handling.
- Reconciliation.
- Dispute handling.
- Downloadable statements.

Do not operate an unauthorised payment aggregation or escrow service.
Use an approved payment provider and legally reviewed settlement model.

======================================================================
15. ADMIN MISSION CONTROL
======================================================================

Create a complete secure admin web application.

15.1 ADMIN ROLES
- Super Admin.
- Finance Admin.
- Advertising Admin.
- Recruitment Admin.
- Lead Admin.
- Creator Admin.
- Subscription Admin.
- Group Admin.
- Content Moderator.
- Security Admin.
- Support Admin.
- Location Admin.
- Read-only Auditor.

15.2 ADMIN MODULES
1. Super Admin dashboard.
2. Glow management.
3. Hush management.
4. User management.
5. Company management.
6. Vendor management.
7. Recruiter verification.
8. Job marketplace.
9. Application management.
10. Lead marketplace.
11. Lead quality and disputes.
12. Advertising manager.
13. App-install campaigns.
14. Creator marketplace.
15. Promoter payouts.
16. Subscription management.
17. Paid content.
18. File management.
19. Group management.
20. Payment management.
21. Financial ledger.
22. Refunds and chargebacks.
23. Creator/vendor payouts.
24. Location hierarchy.
25. Location pricing.
26. Feature flags.
27. Campaign approvals.
28. Content moderation.
29. Copyright complaints.
30. Fraud and risk.
31. Support and grievances.
32. Tax and invoices.
33. Analytics and reports.
34. API/integration health.
35. Audit logs.
36. System configuration.

15.3 INDEPENDENT ON/OFF CONTROLS
- Glow ads.
- Hush ads.
- Job posting.
- Company hiring.
- Individual recruiter posting.
- Lead purchases.
- Individual lead access.
- Bulk lead exports.
- Group lead tools.
- App-install ads.
- Creator marketplace.
- Paid promotions.
- Paid subscriptions.
- Exclusive content.
- Paid documents.
- HD downloads.
- Group creation.
- QR invites.
- Paid group features.
- Business Suite.
- CRM.
- Referral programme.
- Affiliate programme.
- User payouts.
- Vendor payouts.
- Creator payouts.

15.4 PRICING CONTROLS
For every service:
- Default price.
- Minimum price.
- Maximum price.
- Fixed fee.
- Percentage fee.
- Hush price.
- Glow price.
- Combined price.
- State price.
- District price.
- Metro/city price.
- Zone/subzone price.
- Radius price.
- Duration price.
- Quantity/package price.
- Campaign objective price.
- Commission.
- Tax configuration.
- Promotional discount.
- Start/end dates.
- Eligibility conditions.

15.5 ADMIN CHANGE GOVERNANCE
Every critical change records:
- Admin identity.
- Previous value.
- New value.
- Reason.
- Timestamp.
- IP/device/session metadata where lawful.
- Approval status.
- Approver identity.
- Audit reference.

Require two-person approval for high-risk changes:
- Payout bank/UPI destination.
- Platform commission.
- Tax configuration.
- Refund override.
- Ledger adjustments.
- Payment provider settings.
- Super Admin role changes.
- Critical security settings.

Admin cannot silently alter completed financial transactions.

======================================================================
16. PRICING MODEL AND LOW-BUDGET INDIA LAUNCH
======================================================================

All prices below are OPTIONAL TEST PRICES, not fixed requirements or
market-validated rates. Admin must be able to change them.

Possible initial experiments:
- Basic job post: Rs 19-49.
- Featured job post: Rs 49-99.
- Individual lead: admin-configured.
- 10-lead package: Rs 29-49.
- 25-lead package: Rs 59-99.
- Basic local ad: Rs 19-49 platform fee, plus campaign budget.
- App campaign: low minimum campaign budget, subject to provider costs.
- Promotional listing: Rs 19-49.
- Creator subscription: from Rs 29/month.
- Business subscription: from Rs 99/month.
- Group premium tools: from Rs 29/month.
- Paid document: uploader sets price within admin limits.

Do not force every user to subscribe.
Keep basic social posting and basic messaging free unless a clearly
approved product decision states otherwise.

For ads, separate:
A. Advertiser media/campaign budget.
B. Platform service fee.
C. Taxes.
D. Payment provider charges where applicable.

Do not call the entire campaign spend platform profit.

Run controlled pricing experiments. Measure conversion, refund rate,
customer acquisition cost, repeat purchases, support cost and contribution
margin before expanding.

======================================================================
17. COMPLETE SCREEN REQUIREMENTS
======================================================================

17.1 GLOW SCREENS
- Home feed.
- Explore/discovery.
- Search.
- Create post.
- Text/image/video/audio post composer.
- Reels/short video.
- Mood section.
- Hashtag/tagging.
- Profile.
- Business profile.
- Creator profile.
- Jobs.
- Job details.
- Apply flow.
- Application tracker.
- Company hiring dashboard.
- Recruiter dashboard.
- Lead marketplace.
- Lead details.
- Lead purchase.
- Lead export.
- Ads dashboard.
- Campaign creation.
- App-install campaign.
- Creator marketplace.
- Promotion brief.
- Group discovery.
- Group details.
- Subscription plans.
- Paid content.
- Digital products.
- Events.
- Business Suite.
- Earnings.
- Payments.
- Downloads.
- Notifications.
- Privacy/settings.

17.2 HUSH SCREENS
- Inbox.
- Individual chat.
- Group chat.
- Group creation.
- Group settings.
- QR invitation.
- Business inbox.
- Job share.
- Application communication.
- Lead access.
- Lead sharing.
- Document sharing.
- Paid file access.
- Secure preview.
- Download screen.
- Group lead controls.
- Subscription management.
- Payments.
- Earnings.
- Privacy/security.
- Notifications/settings.

17.3 ADMIN SCREENS
- Dashboard.
- Platform switcher.
- Hush controls.
- Glow controls.
- Users.
- Companies.
- Vendors.
- Recruiters.
- Jobs.
- Applications.
- Leads.
- Lead quality.
- Ads.
- App campaigns.
- Creators.
- Promoters.
- Subscriptions.
- Content.
- Files.
- Groups.
- Payments.
- Ledger.
- Refunds.
- Payouts.
- Location management.
- Pricing.
- Moderation.
- Reports.
- Fraud.
- Support.
- Feature flags.
- Permissions.
- Audit logs.
- Integrations.
- System health.

Every screen must include loading, empty, error, success, offline and
permission-denied states where relevant. Use consistent design components
and responsive layouts. Do not create inert buttons.

======================================================================
18. NOTIFICATIONS AND COMMUNICATION
======================================================================

Provide in-app notifications and supported push/email/SMS channels.

Events:
- Job published.
- Job rejected.
- New application.
- Application status changed.
- Interview scheduled.
- Job closing soon.
- Lead delivered.
- Lead credits low.
- Campaign approved/rejected.
- Campaign active/paused/completed.
- Budget nearly exhausted.
- App install attribution report ready.
- Creator application received.
- Promotion approved.
- Creator payout processed.
- Subscription renewal due.
- Payment success/failure.
- Refund status.
- Group invite.
- QR invitation joined.
- Document purchased.
- Download link expiring.
- Security alert.

User preferences must control non-essential notifications. Do not send
unlawful spam or promotional messages without required consent.

======================================================================
19. SECURITY, PRIVACY AND INDIAN COMPLIANCE
======================================================================

Design for applicable Indian laws and current rules, including:
- Digital Personal Data Protection Act and applicable Rules/notifications.
- Information Technology Act and applicable intermediary rules.
- Consumer protection and e-commerce requirements where applicable.
- Advertising and endorsement disclosure requirements.
- Copyright law.
- Payment provider and RBI requirements.
- Applicable GST, invoicing, TDS/TCS and income-tax obligations.
- Employment and recruitment laws where relevant.
- Child safety and age-appropriate design obligations.

Obtain qualified Indian legal and tax review before production launch.
Do not present engineering implementation as legal certification.

Security:
- TLS.
- Encryption at rest.
- Secure password hashing.
- Refresh token rotation.
- Session/device management.
- RBAC.
- Rate limiting.
- Abuse detection.
- Input validation.
- Output encoding.
- CSRF protection where relevant.
- Secure file upload.
- Malware scanning.
- Signed URLs.
- Secrets management.
- Audit logs.
- Backups and recovery.
- Incident response.
- Vulnerability management.
- Dependency scanning.
- Penetration testing.
- Data retention and deletion.
- Data access/export workflows.
- Breach response procedures.

Do not store raw card details. Use the payment provider's secure checkout.
Do not expose secrets in frontend bundles or logs.

Age/content:
- No pornography or prohibited adult content.
- No exploitation, trafficking or sexual abuse.
- No illegal goods/services.
- No fake jobs or scams.
- No private personal-data sales.
- No fraudulent earning schemes.
- No discriminatory recruitment targeting.
- Apply age-appropriate controls and legally required age assurance.
- Restrict risky interactions involving minors.
- Provide reporting, moderation and grievance processes.

======================================================================
20. TECHNICAL IMPLEMENTATION APPROACH
======================================================================

Inspect and preserve the repository's actual stack.

Preferred architectural principles:
- Type-safe frontend and backend.
- Modular domain boundaries.
- PostgreSQL transactional consistency.
- Redis for appropriate cache/queues.
- Object storage for media.
- CDN for delivery.
- Background processing for media, exports and notifications.
- Reliable webhook processing.
- Idempotent payment operations.
- Observability and structured logs.
- API versioning.
- Database migrations.
- Automated backups.
- Disaster recovery.

Do not add a new framework or infrastructure without documenting why
existing technology is insufficient and obtaining approval.

Potential domain modules:
- Identity.
- Profiles.
- Companies.
- Recruitment.
- Applications.
- Leads.
- Campaigns.
- Targeting.
- Location.
- Payments.
- Ledger.
- Subscriptions.
- Creator marketplace.
- Groups.
- Messaging.
- Media.
- Downloads.
- Moderation.
- Notifications.
- Analytics.
- Admin.
- Audit.

Use modular monolith architecture initially if appropriate. Do not create
microservices solely for appearance. Separate services only where scaling,
security or operational requirements justify them.

======================================================================
21. DATABASE AND DATA MODEL CHECKLIST
======================================================================

Inspect existing schema first. Reuse/extend safely. Do not create duplicate
tables without checking.

Expected domain entities may include:
- users
- user_profiles
- companies
- company_members
- business_profiles
- recruiters
- recruiter_verifications
- job_posts
- job_categories
- job_locations
- job_screening_questions
- job_applications
- application_answers
- application_status_history
- interviews
- hiring_offers
- lead_campaigns
- leads
- lead_consents
- lead_entitlements
- lead_purchases
- lead_deliveries
- lead_disputes
- lead_exports
- ad_campaigns
- ad_creatives
- ad_audiences
- ad_locations
- ad_budgets
- ad_events
- app_install_attributions
- creator_profiles
- promotion_campaigns
- creator_applications
- creator_deliverables
- creator_approvals
- subscriptions
- subscription_plans
- subscription_entitlements
- digital_products
- paid_content
- file_assets
- file_access_grants
- downloads
- groups
- group_members
- group_invites
- group_qr_tokens
- group_roles
- payments
- payment_webhooks
- ledger_accounts
- ledger_entries
- refunds
- settlements
- payouts
- invoices
- tax_records
- pricing_rules
- location_hierarchy
- feature_flags
- admin_roles
- admin_permissions
- audit_logs
- moderation_cases
- reports
- notifications
- consent_records
- data_subject_requests

These are conceptual names only. Match the existing naming conventions and
database architecture. Add indexes, constraints, foreign keys, retention
rules and transaction boundaries.

======================================================================
22. TESTING AND ACCEPTANCE CRITERIA
======================================================================

Every feature must be tested from:
A. Individual user.
B. Job seeker.
C. Company/recruiter.
D. Vendor/business.
E. Creator/promoter.
F. Group owner/member.
G. Admin.
H. Finance/auditor.

Mandatory test cases:
1. Individual creates job draft.
2. Company verifies profile.
3. Company adds recruiter.
4. Recruiter posts paid job.
5. Final confirmation shows correct total.
6. Payment is verified server-side.
7. Job passes review and publishes.
8. Candidate applies.
9. Candidate withdraws.
10. Recruiter shortlists candidate.
11. Interview is scheduled.
12. Candidate is marked hired.
13. Fake employer is flagged.
14. Job is rejected with reason.
15. Buyer purchases individual lead.
16. Buyer purchases bulk lead package.
17. Duplicate lead is not charged twice.
18. Consent withdrawal blocks future access as applicable.
19. CSV/XLSX/PDF exports contain only permitted fields.
20. Expired export link is denied.
21. Campaign budget cap is enforced.
22. Campaign duration expiry pauses campaign.
23. Campaign edit triggers new confirmation when price changes.
24. Duplicate payment webhook is idempotent.
25. Payment success with activation failure is recoverable.
26. Refund creates correct ledger entries.
27. App click is not incorrectly counted as install.
28. Fraudulent install is excluded.
29. Creator submits promotion.
30. Creator deliverable is approved/rejected.
31. Creator payout reconciles.
32. Subscription renews.
33. Failed renewal updates entitlements correctly.
34. Cancellation works.
35. Group QR invitation expires.
36. Group member limit is enforced.
37. Group lead export requires consent and permission.
38. Unauthorised document download is denied.
39. File malware scan blocks unsafe upload.
40. Hush can be disabled without disabling Glow.
41. Glow can be disabled without disabling Hush.
42. Admin pricing change is audited.
43. Critical payout setting requires second approval.
44. Unauthorised admin action is blocked.
45. Location permission denial is handled.
46. User can change selected location.
47. User can access privacy and data rights workflows.
48. Notifications respect preferences.
49. Mobile network interruption does not duplicate payments.
50. Load testing covers campaigns, feeds, group membership and exports.

Acceptance:
- No critical security issues.
- No unresolved P0/P1 defects.
- Payment reconciliation passes.
- All paid flows show final confirmation.
- All admin controls are server-enforced.
- All exports are permission-checked.
- All location targeting is privacy-aware.
- All major workflows have automated tests.
- Production builds succeed.
- Migration and rollback procedures documented.
- Monitoring and alerts configured.
- Support and incident procedures documented.

======================================================================
23. IMPLEMENTATION PHASES
======================================================================

PHASE 0 — REPOSITORY AUDIT
- Repository inspection.
- Architecture map.
- Existing feature inventory.
- Security review.
- Gap analysis.
- Product decisions list.
- Implementation plan.

PHASE 1 — FINANCIAL FOUNDATION
- Pricing engine.
- Payment checkout.
- Server verification.
- Webhooks.
- Double-entry ledger.
- Invoices.
- Refunds.
- Admin financial controls.
- Final confirmation UI.

PHASE 2 — COMPANY AND RECRUITMENT
- Company profiles.
- Recruiter verification.
- Job posting.
- Screening questions.
- Candidate applications.
- Hiring dashboard.
- Interview and status tracking.
- Job moderation.

PHASE 3 — LEADS
- Lead matching.
- Consent.
- Individual/bulk packages.
- Lead credits.
- Exports.
- Quality and disputes.

PHASE 4 — LOCATION
- India geographic hierarchy.
- Radius selection.
- Location permissions.
- Location-based pricing.
- Audience matching.

PHASE 5 — ADVERTISING
- Campaign builder.
- Image/video creatives.
- Budget and duration.
- Hush/Glow separation.
- Approval.
- Delivery.
- Analytics.

PHASE 6 — APP INSTALLS
- Store destinations.
- Attribution.
- First-open verification.
- Fraud checks.
- Reports.

PHASE 7 — CREATORS AND PROMOTERS
- Marketplace.
- Business briefs.
- Applications.
- Deliverables.
- Approvals.
- Payouts.

PHASE 8 — SUBSCRIPTIONS
- Plans.
- Recurring payments.
- Entitlements.
- Exclusive content.
- Creator revenue sharing.

PHASE 9 — DOCUMENTS AND DOWNLOADS
- Secure file service.
- Paid access.
- HD downloads.
- Permissions.
- Malware scanning.
- Audit logs.

PHASE 10 — GROUPS
- 1,000-member standard groups.
- QR invites.
- Roles.
- Moderation.
- Consent-based lead features.

PHASE 11 — BUSINESS SUITE
- CRM.
- Customer enquiries.
- Team access.
- Business analytics.
- Advanced recruitment and promotion tools.

PHASE 12 — PRODUCTION READINESS
- Security audit.
- Legal/tax review.
- Performance testing.
- Accessibility.
- Backup/recovery.
- Monitoring.
- Release checklist.

Do not skip financial and security foundations to build promotional screens.

======================================================================
24. REQUIRED DELIVERABLES FROM CLAUDE CODE
======================================================================

Deliver:
1. Repository audit report.
2. Existing vs missing feature matrix.
3. Architecture diagram.
4. Database change plan.
5. API endpoint specification.
6. Screen-by-screen implementation plan.
7. Admin permission matrix.
8. Pricing configuration matrix.
9. Payment and ledger flow.
10. Recruitment workflow.
11. Lead workflow.
12. Advertising workflow.
13. Creator payout workflow.
14. Location targeting workflow.
15. Security and privacy checklist.
16. Legal/tax review checklist.
17. Implementation by phase.
18. Automated test suite.
19. Integration test evidence.
20. Build and deployment instructions.
21. Migration and rollback instructions.
22. Known limitations.
23. Remaining defects.
24. Final release readiness report.

For each implemented feature, report:
- Files changed.
- Database migrations.
- APIs added/changed.
- Screens completed.
- Admin controls.
- Tests executed.
- Test results.
- Security considerations.
- Remaining limitations.

Never report "100% complete" without evidence.

======================================================================
25. FINAL PRODUCT PRINCIPLES
======================================================================

- India-first and mobile-first.
- Tamil, English and other Indian languages supported through localisation.
- Affordable entry-level pricing.
- Free basic social use wherever commercially viable.
- Transparent fees.
- Payment before paid publication/activation.
- Final confirmation before every payment.
- Hush and Glow separately controllable.
- Admin-configurable minimums, maximums, prices and commissions.
- Genuine jobs and genuine leads.
- Consent-based data sharing.
- Privacy by design.
- No fake installs, leads, reviews or engagement.
- No illegal or prohibited adult content.
- Secure payments and auditable accounting.
- Simple user and vendor workflows.
- Strong company hiring tools.
- Measurable advertising.
- Legitimate creator earnings.
- Sustainable recurring business revenue.
- No unapproved feature expansion.
- No breaking existing working features.

FINAL INSTRUCTION:
Start with repository inspection and a complete gap analysis. Then implement
the approved work in the phase order above. Prioritise correctness, security,
payment integrity, privacy, recruitment trust and actual working functionality
over visual demos or feature counts.

======================================================================
APPENDIX B — ORIGINAL PROFESSIONAL SERVICES AND PRICING (PRESERVED)
======================================================================
# VIBELOOP – HUSH & GLOW
## Professional Services, Recruitment, Meetings, Lead Generation and App Installation Monetisation System

### 1. PROJECT OBJECTIVE

Implement a dedicated professional services and revenue generation system within both HUSH and GLOW.

The system must support individual users, IT professionals, freelancers, recruiters, startups, corporate offices, software companies and verified business organisations.

The primary objective is to generate legitimate platform revenue through affordable, transaction-based platform fees without requiring mandatory monthly subscriptions.

The system must focus on five primary revenue categories:

1. Job Posting and Recruitment.
2. Professional Requirements and Networking.
3. Official Meetings and Interviews.
4. Lead Generation and Collection.
5. App Installation and Promotion Campaigns.

All services, platform fees, account eligibility, payment requirements and operational limits must be configurable through the admin panel.

---

### 2. ACCOUNT REGISTRATION AND LOGIN

During registration or login, provide the following account mode options in both HUSH and GLOW:

**A. General Account**

- Personal communication.
- Social media activities.
- General content sharing.
- Normal messaging.
- Friends and community interactions.

**B. Individual Professional Account**

- IT Professional.
- Job Seeker.
- Employee.
- Freelancer.
- Consultant.
- Individual Recruiter.
- Individual Business Owner.
- Software Developer.
- Professional Service Provider.
- Individual App Promoter.

**C. Office and Company Account**

- IT Company.
- Software Development Company.
- Corporate Office.
- Startup.
- HR and Recruitment Agency.
- Business Organisation.
- Consultancy Company.
- Professional Service Company.
- Company App Promoter.

**Common Account Features**

- Free account registration.
- Single account access across HUSH and GLOW.
- General and Professional Mode switching.
- Unique professional account ID.
- Mobile number and email verification.
- Official company email verification.
- Professional identity verification.
- Company registration verification.
- Secure login and device management.
- Account login history.
- Separate personal and professional privacy settings.
- Admin-controlled account eligibility and permissions.

---

# PART A – INDIVIDUAL USER SIDE

### 3. INDIVIDUAL JOB POSTING AND PROFESSIONAL SERVICES

Allow eligible individual users to publish genuine job requirements, freelance opportunities and professional service requirements.

**Features and Suggested Platform Fees**

- Job searching – Free.
- Basic job application – Free.
- Professional profile creation – Free.
- Job interview attendance – Free.
- Individual job posting – ₹5.
- Freelance requirement posting – ₹5.
- Part-time job posting – ₹5.
- Internship requirement posting – ₹5.
- Professional service posting – ₹5.
- IT project requirement posting – ₹9.
- Urgent requirement posting – ₹9.
- Featured professional posting – ₹9.
- Location-targeted professional posting – ₹9.
- Professional portfolio promotion – ₹9.
- Professional verification review – ₹9.
- Job or professional post renewal – ₹3.

**Individual Job and Requirement Posting Form**

- Full Name.
- Professional Account ID.
- Profile Verification Status.
- Job or Requirement Category.
- Job Title.
- Job Description.
- Required Skills.
- Educational Qualification.
- Experience Required.
- Salary or Project Budget.
- Number of Vacancies.
- Employment Type.
- Full-Time, Part-Time, Freelance or Contract.
- Remote, Hybrid or Office-Based.
- State, District, City and PIN Code.
- Application Deadline.
- Preferred Communication Method.
- HUSH, GLOW or Both.
- Posting Duration.
- Platform Fee.
- Final Payment Confirmation.

Paid postings must be activated only after successful payment verification and required approval.

---

### 4. INDIVIDUAL PROFESSIONAL MEETING SYSTEM

Allow individual users to request legitimate professional meetings with verified professionals, companies, recruiters, clients and business organisations.

**Meeting Categories and Suggested Platform Fees**

- Professional Networking Meeting – ₹3.
- Freelancer Discussion – ₹5.
- Professional Guidance Meeting – ₹5.
- Project Collaboration Meeting – ₹5.
- IT Project Meeting – ₹9.
- Client Discussion – ₹9.
- Business Partnership Meeting – ₹9.
- Software Consultation Meeting – ₹9.
- Startup Discussion – ₹9.
- Official Meeting Record Download – ₹5.
- Employer-Requested Job Interview Attendance – Free.

**Individual Meeting Request Form**

- Requester Name.
- Professional Account ID.
- Recipient Name or Company.
- Recipient Verification Status.
- Meeting Category.
- Meeting Title.
- Meeting Purpose.
- Meeting Agenda.
- Preferred Date.
- Preferred Time.
- Meeting Duration.
- Online, Offline or Hybrid Meeting.
- Meeting Location or Online Meeting Link.
- Optional Supporting Documents.
- Platform Fee.
- Payment Confirmation.
- Participant Acceptance.
- Final Meeting Confirmation.

**Meeting Management Features**

- Unique Meeting ID.
- Meeting Request History.
- Accept or Reject Meeting.
- Reschedule Meeting.
- Cancel Meeting.
- Meeting Reminder.
- Meeting Attendance Status.
- Meeting Completion Status.
- Official Meeting Notes.
- Meeting Summary.
- Downloadable Payment Receipt.
- Official Meeting Records.
- Confidential Document Sharing.
- Refund Status.

Only professional, employment, IT, office and business-related meetings must be supported.

Personal paid meetings, dating-related meetings and inappropriate services must be prohibited.

---

### 5. INDIVIDUAL LEAD GENERATION SYSTEM

Allow individual users, freelancers, consultants and professional service providers to create simple lead collection forms.

**Lead Generation Categories**

- Freelance Project Leads.
- IT Project Leads.
- Software Development Leads.
- Professional Service Leads.
- Business Enquiry Leads.
- Client Requirement Leads.
- Consultation Leads.
- Partnership Leads.
- Recruitment Leads.
- Professional Meeting Enquiries.
- App Promotion Enquiries.

**Suggested Platform Fees**

- Basic Lead Form Creation – ₹5.
- Custom Lead Form Creation – ₹9.
- Professional Enquiry Campaign – ₹9.
- Location-Based Lead Campaign – ₹9.
- QR-Based Lead Collection – ₹5.
- HUSH Group Lead Collection – ₹5.
- GLOW Post Lead Collection – ₹9.
- Lead Report Export – ₹5.
- Individual Valid Lead – From ₹1.

**Individual Lead Collection Form**

- Full Name.
- Mobile Number.
- Email Address.
- State.
- District.
- City.
- PIN Code.
- Profession.
- Interested Service.
- Required Skills.
- Experience.
- Expected Budget.
- Availability.
- Additional Requirements.
- Resume or Portfolio Attachment.
- Custom Questions.
- Consent to Share Information.
- Submit Interest Button.

**Easy Lead Collection Features**

- One-Tap Interest Submission.
- Automatic Profile Information Filling.
- Custom Form Builder.
- Mandatory and Optional Fields.
- Shareable Lead Form Link.
- QR Code Lead Form.
- HUSH Chat Lead Form.
- HUSH Group Lead Form.
- GLOW Post Lead Form.
- Professional Profile Enquiry Button.
- Mobile and Email Verification.
- Duplicate Lead Prevention.
- Real-Time Lead Count.
- Lead Status Tracking.
- Individual and Bulk Lead Access.
- Excel, CSV and PDF Export.
- Consent-Based Direct Communication.

Lead submission must remain free. The individual purchasing the lead generation service pays the applicable platform fee.

---

### 6. INDIVIDUAL APP INSTALLATION CAMPAIGNS

Allow individual developers, freelancers and authorised app promoters to promote genuine Android and iOS applications.

**Suggested Installation Campaign Platform Fees**

- Target 10 Installations – ₹5.
- Target 50 Installations – ₹9.
- Target 100 Installations – ₹19.
- Target 500 Installations – ₹39.
- Target 1,000 Installations – ₹69.
- Target 5,000 Installations – ₹199.
- Target 10,000 Installations – ₹349.

**Individual App Campaign Form**

- Individual Account Details.
- Application Name.
- Application Logo.
- Application Description.
- Google Play Store Link.
- Apple App Store Link.
- Android or iOS Selection.
- Campaign Title.
- Target Audience.
- Target Profession.
- Target Location.
- Target Installation Count.
- Campaign Duration.
- HUSH, GLOW or Both.
- Campaign Budget.
- Platform Fee.
- Final Payable Amount.
- Payment Confirmation.

Installation targets must not be represented as guaranteed results.

---

# PART B – OFFICE AND COMPANY SIDE

### 7. VERIFIED OFFICE AND COMPANY ACCOUNT

Provide a dedicated professional account for IT companies, corporate offices, startups, recruiters and business organisations.

**Company Registration Form**

- Legal Company Name.
- Company Display Name.
- Company Logo.
- Company Category.
- Official Email Address.
- Official Mobile Number.
- Company Website.
- Company Registration Number, where applicable.
- GST, CIN or Udyam Details, where applicable.
- Registered Office Address.
- State.
- District.
- City.
- PIN Code.
- Authorised Representative Name.
- Representative Designation.
- HR or Recruiter Details.
- Supporting Verification Documents.
- Verification Status.

**Company Account Features**

- Free Company Account Registration.
- Company Verification Review – ₹49 suggested.
- Official Company Profile.
- Verified Company Identification.
- Multiple Authorised Recruiters.
- Company Team Access.
- Department-Based Permissions.
- Company Account Login History.
- Company Activity History.
- Recruitment History.
- Professional Meeting History.
- Lead Campaign History.
- App Installation Campaign History.
- Payment History.
- Official Invoice Downloads.

Payment of a verification fee must not automatically result in verified status.

---

### 8. OFFICE AND COMPANY JOB POSTING SYSTEM

Allow verified companies and authorised recruiters to publish genuine employment opportunities.

**Job Posting Categories and Suggested Platform Fees**

- Basic Office Job Posting – ₹9.
- IT Job Posting – ₹19.
- Software Developer Recruitment – ₹19.
- Internship Recruitment – ₹5.
- Fresher Recruitment – ₹9.
- Experienced Professional Recruitment – ₹19.
- Urgent Hiring Posting – ₹19.
- Featured Job Posting – ₹19.
- Walk-In Interview Posting – ₹19.
- Remote Job Posting – ₹9.
- Location-Based Recruitment – ₹19.
- Bulk Recruitment Campaign – ₹49.
- Campus Recruitment Campaign – ₹49.
- Recruitment Lead Campaign – ₹29.
- Job Post Renewal – ₹5.

**Company Job Posting Form**

- Verified Company Name.
- Authorised Recruiter Name.
- Department.
- Job Title.
- Job Category.
- Job Description.
- Required Skills.
- Educational Qualification.
- Minimum Experience.
- Maximum Experience.
- Number of Vacancies.
- Minimum Salary.
- Maximum Salary.
- Employment Type.
- Working Days.
- Working Hours.
- Remote, Hybrid or Office-Based.
- Workplace Location.
- Joining Date.
- Application Deadline.
- Screening Questions.
- Resume Requirement.
- Application Method.
- Target Audience.
- HUSH, GLOW or Both.
- Posting Duration.
- Platform Fee.
- Payment Confirmation.

**Company Recruitment Management**

- Total Job Postings.
- Active Job Postings.
- Expired Job Postings.
- Total Applications.
- Verified Applications.
- Candidate Profile Access.
- Resume Access.
- Candidate Filtering.
- Candidate Shortlisting.
- Candidate Rejection.
- Candidate Communication.
- Interview Scheduling.
- Interview Completion.
- Interview Feedback.
- Candidate Selection.
- Recruitment Status.
- Recruitment Reports.
- Payment and Invoice History.

---

### 9. OFFICE AND COMPANY OFFICIAL MEETING SYSTEM

Provide a dedicated official meeting and interview management system for verified organisations.

**Meeting Categories and Suggested Platform Fees**

- HR Interview Scheduling – ₹5.
- Technical Interview Scheduling – ₹9.
- Official Office Meeting – ₹9.
- IT Project Meeting – ₹9.
- Business Discussion – ₹9.
- Vendor Meeting – ₹9.
- Client Meeting – ₹19.
- Corporate Meeting – ₹19.
- Management Meeting – ₹19.
- Panel Interview – ₹19.
- Professional Group Meeting – ₹19.
- Bulk Interview Scheduling – ₹49.
- Official Meeting Report – ₹5.
- Corporate Meeting Report – ₹9.

**Company Meeting Creation Form**

- Verified Company Name.
- Organiser Name.
- Organiser Designation.
- Department.
- Meeting Category.
- Meeting Title.
- Meeting Purpose.
- Meeting Agenda.
- Participant Selection.
- Participant Professional Details.
- Meeting Date.
- Meeting Time.
- Meeting Duration.
- Online, Offline or Hybrid Meeting.
- Office Address or Meeting Link.
- Supporting Documents.
- Meeting Privacy Settings.
- Official Record Requirements.
- Platform Fee.
- Payment Confirmation.
- Participant Acceptance.
- Final Meeting Confirmation.

**Official Meeting Management Features**

- Unique Official Meeting ID.
- Verified Company Identity.
- Authorised Meeting Organiser.
- Participant Invitation.
- Participant Acceptance or Rejection.
- Secure Meeting Access.
- Meeting Reminder.
- Attendance Confirmation.
- Meeting Start and End Records.
- Interview Evaluation.
- Meeting Notes.
- Meeting Minutes.
- Action Items.
- Meeting Completion Status.
- Meeting Rescheduling.
- Meeting Cancellation.
- Official Meeting History.
- Downloadable Meeting Reports.
- Payment Receipt.
- Applicable Tax Invoice.
- Confidential Meeting Records.
- Role-Based Record Access.

Meeting recordings must require appropriate participant consent.

Recruitment interview fees must be paid by the employer or recruiter, not by the job candidate.

---

### 10. OFFICE AND COMPANY LEAD GENERATION SYSTEM

Provide a complete self-service lead collection system for verified companies.

Companies must be able to create and publish simple lead forms directly within HUSH and GLOW without requiring an external website.

**Company Lead Categories**

- IT Recruitment Leads.
- Software Developer Leads.
- Mobile Developer Leads.
- Web Developer Leads.
- UI/UX Designer Leads.
- Software Testing Leads.
- HR Recruitment Leads.
- Office Employee Leads.
- Fresher Recruitment Leads.
- Internship Leads.
- Freelancer Leads.
- Software Customer Leads.
- Business Development Leads.
- Professional Service Leads.
- Vendor Enquiry Leads.
- Client Enquiry Leads.
- Business Partnership Leads.
- Professional Meeting Leads.
- App Promotion Enquiries.

**Company Lead Campaign Creation Form**

- Verified Company Name.
- Campaign Name.
- Lead Category.
- Lead Collection Purpose.
- Target Profession.
- Required Skills.
- Experience Range.
- Educational Qualification.
- Target State.
- Target District.
- Target City.
- Target PIN Code.
- Target Radius.
- Required Lead Count.
- Campaign Duration.
- Custom Form Fields.
- Screening Questions.
- HUSH, GLOW or Both.
- Platform Fee.
- Lead Package Amount.
- Final Payable Amount.
- Payment Confirmation.

**Company Lead Collection Form Fields**

- Full Name.
- Mobile Number.
- Email Address.
- Professional Account ID.
- Current Location.
- Preferred Work Location.
- Educational Qualification.
- Current Profession.
- Current Designation.
- Skills.
- Experience.
- Expected Salary.
- Expected Service Budget.
- Availability.
- Resume.
- Portfolio.
- Custom Screening Questions.
- Consent Confirmation.

Only information relevant to the declared lead collection purpose must be requested.

**Company Lead Management Features**

- Total Form Views.
- Total Form Submissions.
- Total Valid Leads.
- Total Invalid Leads.
- Duplicate Lead Count.
- Verified Contact Count.
- Purchased Lead Entitlement.
- Delivered Lead Count.
- Remaining Lead Entitlement.
- Lead Source.
- Lead Submission Date.
- Lead Status.
- Interested Lead.
- Contacted Lead.
- Shortlisted Lead.
- Converted Lead.
- Rejected Lead.
- Individual Lead Access.
- Bulk Lead Access.
- Lead Filtering.
- Lead Search.
- Lead Export.
- Excel, CSV and PDF Downloads.
- Secure HUSH Communication.
- Lead Dispute Management.
- Invalid Lead Replacement or Refund.

---

### 11. COMMON LEAD PACKAGE PRICING

The following suggested lead packages must be available to both individual users and company accounts.

- 1 Valid Lead – ₹1.
- 10 Valid Leads – ₹9.
- 25 Valid Leads – ₹19.
- 50 Valid Leads – ₹35.
- 100 Valid Leads – ₹69.
- 250 Valid Leads – ₹149.
- 500 Valid Leads – ₹249.
- 1,000 Valid Leads – ₹449.
- 5,000 Valid Leads – ₹1,999.
- 10,000 Valid Leads – ₹3,499.
- Custom Lead Package – Admin-Configured.

**Lead Quality Requirements**

- Genuine Form Submission.
- Valid Contact Information.
- Relevant Lead Category.
- Relevant Location.
- User Consent Verification.
- Duplicate Lead Prevention.
- Spam Submission Prevention.
- Fraudulent Lead Prevention.
- Lead Submission Timestamp.
- Campaign Source Identification.
- Secure Lead Access.
- Lead Download History.
- Invalid Lead Dispute Management.

The platform must not sell private contact information, private conversations or group member information without specific informed consent.

Lead packages must represent valid lead entitlements. Delivery timelines and refund or replacement conditions must be clearly disclosed.

---

### 12. OFFICE AND COMPANY APP INSTALLATION CAMPAIGNS

Allow verified companies to promote their Android and iOS applications through HUSH and GLOW.

**Suggested Installation Campaign Platform Fees**

- Target 100 Installations – ₹19.
- Target 500 Installations – ₹39.
- Target 1,000 Installations – ₹69.
- Target 5,000 Installations – ₹199.
- Target 10,000 Installations – ₹349.
- Target 25,000 Installations – ₹599.
- Target 50,000 Installations – ₹999.
- Target 100,000 Installations – ₹1,999.
- Target 500,000 Installations – ₹5,999.
- Target 1,000,000 Installations – ₹9,999.
- Custom Installation Campaign – Admin-Configured.

**Company App Installation Campaign Form**

- Verified Company Name.
- Application Name.
- Application Logo.
- Application Description.
- Google Play Store Link.
- Apple App Store Link.
- Android or iOS Selection.
- Campaign Title.
- Campaign Description.
- Campaign Image or Video.
- Target Audience.
- Target Profession.
- Target State.
- Target District.
- Target City.
- Target PIN Code.
- Target Radius.
- Target Installation Count.
- Campaign Duration.
- Daily Campaign Budget.
- Total Campaign Budget.
- HUSH, GLOW or Both.
- Platform Fee.
- Applicable Taxes.
- Final Payable Amount.
- Payment Confirmation.

**App Installation Campaign Analytics**

- Total Campaign Impressions.
- Total Campaign Reach.
- Total Application Link Clicks.
- Google Play Store Link Clicks.
- Apple App Store Link Clicks.
- Verified Attributed Installations.
- First App Opens.
- Completed Registrations.
- Duplicate Installation Events.
- Invalid Installation Events.
- Campaign Target Progress.
- Cost Per Attributed Installation.
- Campaign Budget Utilisation.
- Remaining Campaign Budget.
- Campaign Completion Status.
- Downloadable Campaign Report.

Installation tracking must use supported attribution integrations and verified events.

App store link clicks must not be counted as installations. Fake installations, duplicate installations and fraudulent registration events must not be counted as valid results.

Campaign advertising budgets must remain separate from platform revenue.

---

# PART C – HUSH AND GLOW INTEGRATION

### 13. HUSH PROFESSIONAL FEATURES

- Professional Account Mode.
- Verified Company Account.
- Private Job Sharing.
- Professional Job Application.
- Secure Recruitment Communication.
- Private Interview Scheduling.
- Official Meeting Requests.
- Private Professional Meetings.
- Professional Group Lead Forms.
- One-Tap Lead Submission.
- Confidential Document Sharing.
- Professional Enquiry Management.
- App Installation Promotion.
- Platform Fee Collection.
- Official Meeting Records.
- Payment and Invoice History.

### 14. GLOW PROFESSIONAL FEATURES

- Professional Account Mode.
- Verified Company Profile.
- Public Job Posting.
- Featured Job Posting.
- Professional Requirement Posting.
- Professional Networking.
- Public Recruitment Campaigns.
- Business Enquiry Posts.
- One-Tap Apply Button.
- I'm Interested Button.
- Request Meeting Button.
- Custom Lead Collection Forms.
- Public Lead Campaigns.
- Company Promotion.
- App Installation Campaigns.
- Location-Based Promotion.
- Professional Campaign Analytics.
- Platform Fee Collection.
- Payment and Invoice History.

Every eligible paid service must support HUSH only, GLOW only or HUSH and GLOW together.

Private meeting records, confidential documents and authorised candidate information must remain restricted regardless of platform selection.

---

# PART D – PLATFORM FEES AND PAYMENT SYSTEM

### 15. MINIMUM PLATFORM FEE CONFIGURATION

Support affordable platform fees starting from ₹1, subject to payment processing feasibility.

Admin must be able to configure:

- Individual User Platform Fee.
- Office Account Platform Fee.
- Company Account Platform Fee.
- Recruiter Account Platform Fee.
- HUSH Platform Fee.
- GLOW Platform Fee.
- Combined Platform Fee.
- Minimum Service Fee.
- Maximum Service Fee.
- Fixed Platform Fee.
- Percentage-Based Platform Fee.
- Per-Lead Platform Fee.
- Per-Meeting Platform Fee.
- Per-Job Posting Platform Fee.
- Per-Campaign Platform Fee.
- Installation Target-Based Platform Fee.
- Quantity-Based Pricing.
- Duration-Based Pricing.
- Location-Based Pricing.
- Free Usage Limits.
- Promotional Pricing.
- Tax Configuration.
- Refund Configuration.

Only one applicable pricing rule or clearly itemised combination of distinct services must be applied. Duplicate charges must be prevented.

### 16. PAYMENT AND FINAL CONFIRMATION WORKFLOW

1. Select Individual or Office Account.
2. Select Required Professional Service.
3. Select HUSH, GLOW or Both.
4. Complete the Required Form.
5. Verify Account Eligibility.
6. Select Quantity, Location and Duration.
7. Calculate the Applicable Platform Fee.
8. Display Complete Service Details.
9. Display Platform Fee, Taxes and Final Amount.
10. Display Cancellation and Refund Conditions.
11. Obtain Explicit User Confirmation.
12. Collect Payment.
13. Verify Payment Through the Server.
14. Complete Required Service Approval.
15. Obtain Participant Acceptance for Meetings.
16. Activate or Confirm the Service.
17. Generate a Unique Service Reference ID.
18. Generate Payment Receipt and Applicable Invoice.
19. Update the User or Company Dashboard.
20. Update the Admin Financial Ledger.

No paid service must be activated based only on a client-side payment success message.

### 17. OPTIONAL SMALL-AMOUNT SERVICE CREDIT PACKAGES

To simplify small platform fee payments, support optional prepaid, non-transferable service credit packages through a legally reviewed payment arrangement.

- Mini Package – ₹10.
- Basic Package – ₹25.
- Standard Package – ₹50.
- Professional Package – ₹100.
- Business Package – ₹250.
- Corporate Package – ₹500.
- Enterprise Package – ₹1,000.

Maintain complete purchase, usage, refund, expiry and invoice records.

The service credit system must not operate as an unauthorised financial wallet or payment aggregation service.

---

# PART E – COMPLETE ADMIN CONTROL PANEL

### 18. ADMIN MANAGEMENT MODULES

- Individual User Management.
- Professional Account Management.
- Office Account Management.
- Company Account Management.
- Recruiter Management.
- Company Verification Management.
- Professional Verification Management.
- Job Category Management.
- Job Posting Management.
- Recruitment Campaign Management.
- Professional Requirement Management.
- Meeting Category Management.
- Official Meeting Management.
- Interview Management.
- Lead Category Management.
- Lead Form Template Management.
- Custom Form Field Management.
- Lead Package Management.
- Lead Quality Management.
- Lead Export Management.
- App Installation Campaign Management.
- Installation Attribution Management.
- Campaign Budget Management.
- Location Management.
- Platform Fee Management.
- Payment Management.
- Refund Management.
- Invoice Management.
- Tax Management.
- Revenue Management.
- Fraud Management.
- Complaint Management.
- Account Suspension Management.
- Role and Permission Management.
- Security and Audit Management.

### 19. ADMIN SERVICE CONTROLS

Provide independent enable, disable, pause, approve, reject and suspend controls for:

- HUSH Professional Services.
- GLOW Professional Services.
- Individual Paid Services.
- Company Paid Services.
- Job Posting.
- Featured Job Posting.
- Professional Requirement Posting.
- Official Meeting Requests.
- Interview Scheduling.
- Lead Form Creation.
- Individual Lead Purchases.
- Bulk Lead Purchases.
- Lead Export.
- App Installation Campaigns.
- Service Credit Packages.
- Payment Collection.
- Refund Processing.
- Promotional Pricing.

All important admin actions must be recorded with the administrator identity, previous value, updated value, reason and timestamp.

### 20. ADMIN REVENUE DASHBOARD

Display separate revenue reports for:

- Individual User Revenue.
- Office Account Revenue.
- Company Account Revenue.
- Recruiter Revenue.
- HUSH Revenue.
- GLOW Revenue.
- Combined Platform Revenue.
- Job Posting Revenue.
- Professional Posting Revenue.
- Official Meeting Revenue.
- Interview Scheduling Revenue.
- Lead Form Revenue.
- Individual Lead Revenue.
- Bulk Lead Package Revenue.
- App Installation Campaign Platform Fees.
- Verification Service Revenue.
- Official Record Export Revenue.
- Daily Revenue.
- Weekly Revenue.
- Monthly Revenue.
- Annual Revenue.
- Gross Platform Revenue.
- Payment Processing Expenses.
- Refund Amount.
- Applicable Taxes.
- Net Platform Revenue.
- Transaction Reconciliation.

Prepaid service credit purchases, undelivered lead entitlements, advertising budgets and taxes must be accounted for separately from earned platform revenue.

---

# PART F – SECURITY AND PROFESSIONAL SAFETY

### 21. MANDATORY SECURITY REQUIREMENTS

- Secure Authentication.
- Mobile and Email Verification.
- Company Identity Verification.
- Authorised Recruiter Verification.
- Role-Based Access Control.
- Secure Account Switching.
- Login and Device History.
- Encryption in Transit and at Rest.
- Secure Document Sharing.
- Consent-Based Lead Collection.
- Personal Information Protection.
- Confidential Meeting Record Protection.
- Secure File Downloads.
- Expiring Download Links.
- Download Access History.
- Duplicate Lead Prevention.
- Fake Company Prevention.
- Fake Job Prevention.
- Fraudulent Installation Prevention.
- Secure Payment Verification.
- Financial Transaction Audit Logs.
- Account Reporting and Blocking.
- Data Retention and Deletion Controls.
- Applicable Indian Privacy and Data Protection Compliance.

### 22. STRICT PLATFORM RESTRICTIONS

- No Fake Job Postings.
- No Fake Company Verification.
- No Fake Lead Generation.
- No Fake App Installations.
- No Guaranteed Employment Claims.
- No Unauthorised Sale of Personal Information.
- No Unauthorised Meeting Recordings.
- No Personal Paid Meetings.
- No Dating-Related Paid Meetings.
- No Illegal or Inappropriate Professional Services.
- No Hidden Platform Fees.
- No Duplicate Payment Collection.
- No Mandatory Job Application Charges.
- No Recruitment Interview Attendance Charges for Candidates.
- No Automatic Verification Approval Based on Payment.

---

### 23. FINAL IMPLEMENTATION REQUIREMENTS

The complete system must be implemented across both HUSH and GLOW using the existing approved VibeLoop architecture.

- Support both individual and office/company accounts.
- Keep account registration free.
- Keep basic messaging and social media activities free.
- Keep basic job searching and applications free.
- Enable optional paid professional services.
- Support minimum platform fees starting from ₹1.
- Collect payment before paid service activation.
- Provide simple and mobile-friendly forms.
- Provide one-tap lead collection.
- Support individual and bulk lead packages.
- Support genuine professional meeting requests.
- Maintain official meeting and interview records.
- Support measurable app installation campaigns.
- Provide independent HUSH and GLOW pricing.
- Provide separate individual and company pricing.
- Provide complete admin configuration.
- Maintain secure payment and financial records.
- Avoid unnecessary AI/ML integrations.
- Avoid unnecessary third-party API expenses.
- Reuse existing application components wherever possible.
- Prevent duplicate features, duplicate database records and duplicate payment collection.
- Ensure all services work end-to-end across mobile applications, backend, database and admin panel.

### 24. FINAL BUSINESS MODEL

VibeLoop must operate as a combined social communication and professional opportunity platform, generating legitimate revenue from individual users, IT professionals, freelancers, recruiters, corporate offices and verified companies.

The primary revenue model must remain affordable, usage-based and fully admin-controlled.

All prices mentioned in this specification are proposed introductory prices. They must remain configurable and must be reviewed against actual operating costs, payment processing feasibility, applicable app-store requirements and Indian legal and tax requirements before production activation.

No revenue, lead delivery, employment outcome or installation count must be falsely guaranteed.

**END OF PROFESSIONAL SERVICES AND MONETISATION SPECIFICATION**
