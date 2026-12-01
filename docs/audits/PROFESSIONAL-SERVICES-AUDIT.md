# Professional & Business Services (Vibe Work) — audit

Enterprise Master §15 (EM-15-001…026), required deliverable EM-26-018. State on 28 Nov 2026, branch `task/170-hiring-dendo-01`
plus open PRs #254 (account modes), #277 (professional profile), #292 (organisation workspace). Nothing here is deployed.

**Status key:** Built = code and tests exist (merged or waiting to merge). Partial = some of it exists. Owner = needs an owner
decision or an outside provider before it can be finished.

## Requirement by requirement

| ID | Requirement | Status | Where | What's left |
|---|---|---|---|---|
| EM-15-001 | Dedicated professional section | Built | `GET /pro/home` (routes_pro_hub), account modes #254 | app screens (vibeloop2 #396) |
| EM-15-002 | Business registration | Built | `PUT /org/legal` — CIN / Udyam / GSTIN with GSTIN check digit (#292) | — |
| EM-15-003 | Business verification | Built (fee Owner) | `POST /org/verify` evidence → `/admin/orgs/{oid}/verify` staff review | ₹49 fee waits for the price book (#157) |
| EM-15-004 | Professional profiles | Built | `/me/pro-profile`, `/users/{handle}/pro-profile`, staff verification queue (#277) | — |
| EM-15-005 | Company profiles | Built | `GET /companies/{oid}` — verified orgs only; registration numbers never published | — |
| EM-15-006 | Job posting | Built | `/hiring/jobs` create/edit/pause/resume/close, staff review before publishing | — |
| EM-15-007 | Internship posting | Built | `job_type=internship` + `duration_months` column | — |
| EM-15-008 | Candidate applications | Built | `POST /hiring/jobs/{jid}/apply` — adults with job opt-in, consent required, one per job | — |
| EM-15-009 | Resume uploads | Built | own private upload only; CV kept 180 days after the job closes, then pruned | — |
| EM-15-010 | Lead generation forms | Partial | ad lead forms (routes_ad_creatives); V2 lead builder is HGV2-13 | vibeloop3 / HGV2-13 |
| EM-15-011 | Business enquiry forms | Built | `POST /companies/{oid}/enquiries`, `GET/POST /org/enquiries` — kept 90 days | — |
| EM-15-012 | Professional meeting requests | Built | `POST /meetings`, service booking `POST /users/{handle}/services/{sid}/book` | — |
| EM-15-013 | Interview scheduling | Built | meetings kind=interview, reschedule, IST times | — |
| EM-15-014 | Meeting confirmations | Built | `POST /meetings/{mid}/respond` → confirmed + notices | — |
| EM-15-015 | Appointment reminders | Built | `remind_meetings` — one notice about 1 hour before a confirmed meeting | push delivery uses the existing push rails |
| EM-15-016 | Application tracking | Built | `GET /hiring/me/applications`, withdraw, status changes notify the candidate | — |
| EM-15-017 | Employer dashboards | Built | `GET /hiring/employer/dashboard`, per-job applicant pipeline | — |
| EM-15-018 | Candidate dashboards | Built | `GET /hiring/me/applications` + `/pro/home` | — |
| EM-15-019 | Platform fee configuration | Partial | commission rules + price book (#157, vibeloop3) | paid services wait for #157 |
| EM-15-020 | Payment receipts | Partial | GST tax invoices (journal.py) | professional payments wait for #157 checkout |
| EM-15-021 | Refund management | Built (existing) | refunds with maker-checker | — |
| EM-15-022 | Lead analytics | Partial | `/business/leads` listing | charts belong to HGV2-14 (lead inbox) |
| EM-15-023 | Fraud reporting | Built | `POST /hiring/jobs/{jid}/report` (fake / fee_asked / misleading_pay / scam), auto-pause on repeated reports, staff remove | — |
| EM-15-024 | Admin controls pricing, eligibility, region, verification, publication | Partial | `hiring.enabled` switch, staff job review, org/pro verification queues, seats | regional availability + pricing wait for #157 / zone lock |
| EM-15-025 | Show fees before payment | Built | `POST /pricing/quote` itemised lines + GST; paid bookings refused (409) until checkout exists rather than faked | — |
| EM-15-026 | No misleading jobs / payment demands | Built (policy Owner) | jobs asking candidates for a fee/deposit are rejected; `fee_asked` report reason | legal review of the recruitment rules text |

**Totals:** 19 built · 5 partial · 2 built with an owner item left (fee, legal text). 0 missing.

## Safety and privacy rules applied
- Hiring, professional profiles and applying are adults-only (V2 decision 16).
- Professional data is kept apart from the social profile, with its own visibility setting (public / connections / private) and blocks respected.
- Retention: CVs 180 days after the job closes, enquiries 90 days, meetings 1 year (V2 decisions).
- Verification is evidence-based and staff-reviewed. It is never bought, and staff can't decide their own request.
- Writes that two requests could make at the same moment are race-safe (`kvutil.kv_put` / `kv_lock`), with parallel-request tests.
- Every state change writes an audit-log entry. Account erasure removes the hiring rows (`test_erasure_covers_hiring`).

## Tests
`test_pro_profile`, `test_org`, `test_hiring`, `test_meetings`, `test_services`, `test_company_enquiry`, `test_pro_hub`,
`test_v2_release_hiring`, `test_kv_races`. Last full local run: 795 passed. The only failures were 3 lifereel tests that need reportlab, which isn't installed locally.

## Not in this lane (owned elsewhere, so not duplicated)
Lead form builder and inbox (HGV2-13/14), price book and checkout (#157), service credits (HGV2-22), app screens (vibeloop2 #396).
