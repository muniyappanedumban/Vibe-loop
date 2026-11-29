# India-only Admin Control §08 — users / professional / organisations / jobs / leads (vlq #316, dendo-80, 28 Nov)
Read against origin/develop + open PRs (git show/grep). Columns: control · status · where · admin-editable · server-enforced · gap/owner.

| # | Control (owner rule) | Status | Where | Editable | Enforced | Gap → owner |
|---|---|---|---|---|---|---|
| 1 | Paid/pro/jobs/leads are 18+ | PARTIAL | develop routes_account_mode `_adult`; #277 pro profile 403; #396 hiring `_adult`; #269 lead forms teen check | no (fixed rule — correct) | yes per module | three different checks; price-book checkout: vibeloop3 adds 18+ (403) on quote/confirm in task #314; owners converge on one helper |
| 2 | No candidate fee | IN PR | #396 routes_hiring CANDIDATE_FEE reject; routes_meetings "candidates never pay" | no (fixed rule — correct) | yes | payment-demand term list not admin-editable → vibeloop4/#396 (optional) |
| 3 | ₹49 company review, refundable if no review | PARTIAL | #278 price_book line `verification` ₹49 refundable flag | price via price book (maker-checker) | marks only | vibeloop3 adds price_book.refund_unreviewed(db, order_id, reason) (maker-checker, idempotent, task #314); vibeloop4's org verify (#292) calls it when a review closes unperformed |
| 4 | File caps 1 GB / 4 GB | IN PR | #299 transfer_limits: 1 GB general, 4 GB verified pro/org seat; limits.uploadMaxMB / uploadMaxProMB | yes (SETTINGS) | yes (413/507) | per file; per-transfer cap only if owner means that → decision |
| 5 | Closed lead forms 90 d | PARTIAL → this PR | policy key `leadFormsDays` (90) + `days()` helper; #269 has per-form retention but `purge_expired` is never scheduled and counts from submission | yes (this PR) | when #269 reads `days()` and schedules purge | vibeloop1 (#269) |
| 6 | Temp groups 30 d after close | PARTIAL → this PR | key `tempGroupsDays` (30); #302 closes groups but never purges | yes (this PR) | when #302 purges with `days()` | vibeloop2 (#302) |
| 7 | CVs 180 d after job close | IN PR + this PR | #396 RESUME_KEEP_MS constant + prune loop; key `cvAfterJobCloseDays` (180) | yes (this PR) | yes once #396 reads `days()` | vibeloop4/vibeloop2 (#396) |
| 8 | Meeting records 1 y | IN PR + this PR | #396 routes_meetings KEEP_MS; key `meetingRecordsDays` (365) | yes (this PR) | yes once #396 reads `days()` | #396 |
| 9 | Org roles / seats / verification desk | IN PR | #292 routes_org ROLES, DEFAULT_SEATS=5, /admin/orgs verify + seats; biz_access GRANTS | per org | yes | default seats not in SETTINGS; desk under finance perm (maybe moderation) → vibeloop4 |
| 10 | Professional profile admin | PARTIAL | #277 /admin/pro-verifications (no self-decide) | queue | yes | no publication approval, no India/region availability switch → vibeloop4 |
| 11 | Job moderation | IN PR | #396 pending_review → /admin/hiring/jobs review; hiring.enabled | yes | yes | — |
| 12 | Lead form switch + caps | PARTIAL | features.leadForms (off) #269 | switch yes | yes | no per-user/per-form caps → vibeloop1 (#269) |

This PR (task/316-dendo-80) adds the four retention keys to the ONE retention policy (no parallel config), a `days(db, key)`
helper, per-key module + live status on GET /admin/retention/policy, and the admin Retention page rows that say
"takes effect when this module ships" until the owning module reads them — no control pretends to work before it does.

## Owners agreed (28 Nov)
- vibeloop4: hiring/meetings read `days()` (fallback 180/365 until #492); `limits.orgDefaultSeats` (#292); pro-profile publication
  approval + India/region availability switch (#277); /org/verify needs the paid ₹49 line and calls
  `price_book.refund_unreviewed` when a request closes unreviewed (after #278/#314).
- vibeloop3 (#314): 18+ on paid quote/confirm; `refund_unreviewed` via maker-checker, idempotent.
- vibeloop2 (#302): temp groups purge after `days(db, "tempGroupsDays")` once #492 is in.
- vibeloop1 (#269): purge reads days(db, "leadFormsDays") from form close, scheduled in jobs.py; per-user form + per-form response caps.
- Progress (vibeloop4): ₹49 review + auto-refund DONE on task/org-verify-fee-vibeloop4 (#493 + #292; switch fees.companyReviewFee;
  refund on withdrawn / 14-day expiry / staff-unable). Hiring + meetings read days() with 180/365 fallback (task/170-hiring-dendo-01).
  #277 publication approval + region switch and #292 limits.orgDefaultSeats: follow-ups after wave 1.
