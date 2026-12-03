# India compliance map — IT Rules 2021 and DPDP Act 2023

What the law asks of a social media + messaging platform in India, where VibeLoop does it today and what is left.
This is an engineering map, not legal advice: have counsel review before production.

Status words: **DONE** (in code, tested) · **CONFIG** (built; owner must fill content or switch on) · **TODO** (not built).

## IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021

| Requirement | Where in VibeLoop | Status |
|---|---|---|
| Publish rules, privacy policy, user agreement; inform users at least yearly | Admin → Pages (`house-rules`, privacy, terms), Privacy Promise screen | CONFIG — publish final legal text |
| Grievance Officer name + contact published (Rule 3(2)) | `GET /speakup/grievance-officer` reads the admin page `grievance-officer` (contacts items); returns `configured: false` until published | CONFIG — create + publish the page |
| Acknowledge a complaint within 24 hours | Speak Up SLA: `sla.ackDueAt`; first staff update = acknowledgement; overdue badge + "Overdue only" filter in Admin → Speak Up | DONE |
| Resolve within 15 days | `sla.resolveDueAt` = filed + 15 days for general grievances | DONE |
| Content-removal requests within 72 hours (2022 amendment) | Harassment / violation / scam / impersonation reports **with a target** get a 72 h window | DONE |
| Intimate / morphed imagery removed within 24 hours (Rule 3(2)(b)) | Category `intimate_imagery`: priority urgent, 24 h window, remove-content action | DONE (mobile category list update pending, see below) |
| Take down on court / government order within 36 hours | Admin → Speak Up → "Record a legal / government order" → urgent `legal_order` ticket with a 36 h clock; act with Remove content / Suspend; runbook in INCIDENT_RESPONSE.md | DONE |
| Preserve removed content and records for 180 days | Audit log (Paper Trail); posts are hidden, not hard-deleted | DONE for posts; check media purge job keeps 180 days |
| Voluntary user verification; verified badge | ID Desk + creator verification | DONE |
| Significant Social Media Intermediary (5 M+ users): Chief Compliance Officer, Nodal Contact, Resident Grievance Officer in India, monthly compliance report, proactive tech for CSAM/rape content, first-originator traceability for messaging | — | TODO at scale (monthly report can be generated from Speak Up + Mod Queue data; traceability conflicts with E2EE design — legal call) |

## Digital Personal Data Protection Act, 2023 (+ DPDP Rules)

| Requirement | Where in VibeLoop | Status |
|---|---|---|
| Notice before consent (what data, why, how to withdraw, how to complain) | Privacy Promise + onboarding privacy preset (Onboarding v2, vlq #34) | CONFIG — final notice text, 8 languages |
| Consent withdrawal as easy as giving it | Settings → Privacy toggles, delete account | DONE |
| Right to access / correction / erasure | Download my data, edit profile, Delete account (grace period), privacy requests queue in Admin → Privacy Desk with SLA setting (`dsarSlaDays`) | DONE |
| Right to nominate (s14) | `GET/PUT/DELETE /me/nominee`; staff view `GET /admin/users/{id}/nominee` (audited); switch `privacy.nominee` | DONE (API; mobile form pending) |
| Children (<18): verifiable parental consent; no tracking/targeted ads | Switch `safety.parentalConsent`: teens read-only until a guardian confirms an emailed code (`/me/guardian-consent`) or staff record offline verification (Admin → Privacy → Guardian consent). Reporting harm is never blocked. Teens get contextual ads only (ADS-1b) | DONE (API + admin; mobile screen pending) |
| Reasonable security safeguards | Encryption at rest for provider keys (Fernet), TLS, RBAC on all 206 admin routes, rate limits, audit log; see SECURITY.md | DONE (keep scanning: vlq #94) |
| Breach notice to the Data Protection Board and affected users | Admin → Incidents + docs/INCIDENT_RESPONSE.md (roles, deadlines, templates) | DONE (process) |
| Delete data when purpose ends | Account erasure job; upload cleanup | DONE |
| Grievance redressal for data principals | Speak Up `grievance` category with the same SLA | DONE |
| Data stays in India | AWS ap-south-1 (Mumbai) | DONE |

## Other

- **CERT-In directions (2022):** report cyber incidents within 6 hours; keep ICT logs for 180 days in India; sync clocks to NTP. → Runbook in INCIDENT_RESPONSE.md; 180-day log shipping on the prod host is part of vlq #93.
- **GST on platform fees, subscriptions and ads:** vlq #78 (GST snapshots) and #72 (ads billing).
- **Payment aggregator rules:** money flows go through RBI-licensed gateways (Razorpay / Cashfree); VibeLoop never stores card data.

## Open follow-ups

1. Mobile Speak Up category list (`mobile/src/screens/Hub.tsx`, held by vibeloop2) — add `grievance` ("Grievance / complaint to the Grievance Officer") and `intimate_imagery` ("Private or morphed images of me") and show `sla.resolveDueAt` on "My tickets".
2. Owner: publish the `grievance-officer` page (name, email, postal address in India, working hours).
3. Mobile screens for Guardian consent (Settings → Guardian consent: enter guardian name/email, type code) and Nominee (Settings → Privacy) — APIs are live.
4. Production log retention for 180 days (vlq #93) and counsel review of INCIDENT_RESPONSE.md templates.
