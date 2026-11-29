# Vibe Reach advertising — §03 tenants/roles, §21 security, §11 professional, A14 (vibeloop4, vlq #303)

Reconciled 28 Nov 2026 against develop, the open PRs and this branch (task/154-org-workspace-dendo-01, #292). Labels:
VERIFIED (code + test), PARTIAL, MISSING, IN PR.

| Requirement | Status | Where |
|---|---|---|
| Advertiser team: owner, campaign manager, creative editor, analyst, lead operator, billing manager, read-only | VERIFIED (this branch) | org workspace roles (#292) + `biz_access.GRANTS`; invites/role changes via `/org/members` (owner/admin only) |
| Brand-level permission on every `/business/*` endpoint | VERIFIED (this branch) | `BusinessAccessMiddleware` + `biz_access.RULES` decide the permission from method+path; `routes_advertisers.my_adv` (used by all 18 business handlers) enforces it — new endpoints are covered automatically, unknown paths need owner/admin |
| Exports need permission | VERIFIED for `/business/*` (`reports.export`, `leads.export`) | lead-form CSV export lives in #269 (`/lead-forms/{fid}/export.csv`, form owner only) — IN PR, owner-scoped |
| Step-up for money changes and sensitive exports | VERIFIED (this branch) | `billing.write` → step-up scope `payment`; exports → `export` (security.stepUp switch) |
| Tenant isolation (cross-tenant ids) | VERIFIED | `test_biz_roles::test_no_privilege_escalation_and_tenant_isolation`; hiring `test_v2_release_hiring::test_cross_tenant_hiring_isolation` |
| Privilege escalation | VERIFIED | a member can't change roles or invite (`/org/members` owner/admin only); staff role changes need step-up (#335) |
| Malicious upload | VERIFIED | `test_archive_check.py` (zip/docx bombs, traversal), upload type sniffing `routes_uploads.ALLOWED` |
| Malicious URL / SSRF | VERIFIED (no server fetch) | ad creatives and Our apps store links only, never fetched server-side; link posts (#390) "never fetched by the server" |
| Webhook replay | VERIFIED | `test_refund_rail.py::test_razorpay_send_then_webhook_settles` (replay is a no-op) |
| §11 professional / recruiter verification | VERIFIED (hiring branch) | evidence-based staff review for professionals (#277) and organisations (#292); only verified posters can publish jobs |
| §11 candidates never pay to apply or interview | VERIFIED (hiring branch) | jobs asking for fees refused (`CANDIDATE_FEE`), `fee_asked` report reason, interviews with `feeInr` refused ("Candidates never pay for interviews") |
| Hush stays ad-free | owned by the ads sessions (vibeloop3 / Adworks) | not changed here |

Tests: `tests/test_biz_roles.py` (4) plus org, ad creatives, ad measure, journal, Spark Boost, staff-access suites — 34 passed.
