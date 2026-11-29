# India-only Master Admin Control — §14 Support, Connect, staff roles, Pulse (vibeloop6, vlq #317)
Spec: `.coord/OWNER_SPEC_INDIA_ONLY_ADMIN_CONTROL_2026-11-28.md` §14. Audited on the wave-1 integration tip `68f1ec61` (develop + 129 PRs).
Columns follow §15: req · control · scope · route · API · DB · permission · test · evidence · status.

| Req | Control | Scope | Admin route | API | DB | Permission | Test | Evidence | Status |
|---|---|---|---|---|---|---|---|---|---|
| §14-01 | Support contact = support@dendo.store | all | Content → Hit Us Up page | `GET /pages/hit-us-up` | `pages.items` | content.write | `test_seed_support_contact` (this PR) | seed_v5 had `support@vibeloop.app (placeholder — replace)`; fixed in this PR. `routes_my_orders` already uses support@dendo.store | **FIXED for new installs.** Existing staging DB keeps the placeholder until an admin edits the page (no live data migration, per spec) → BLOCKER B-14-1 |
| §14-02 | Support desk (tickets, SLA, assignment) | Hush + Glow | `#/support` (SupportDesk) | `/admin/support/*`, Speak Up | `tickets` | support.* | existing `test_support*`, `test_grievance*` | page + routes present | VERIFIED (existing) |
| §14-03 | Vibe Connect — provider control layer (on/off, quotas, spend caps, module + zone allow-lists, emergency off) | per plug, per zone | All Keys → Vibe Connect | `/admin/connect/*` | kv `connect` | config.write | existing `test_connect*` | `backend/app/connect.py` docstring: zones allow-list, global emergency off; essential paths bypass | VERIFIED (existing) |
| §14-04 | Staff role: super admin | platform | Staff → Role Matrix | `/admin/staff/*` | `staff_roles` | owner | existing `test_admin_roles` | `super_admin` in STAFF_ROLES | VERIFIED |
| §14-05 | Staff role: regional admin | zone-scoped | Role Matrix + Staff security scope | same | same | — | existing EM-19 tests | `regional_admin` (moderation/support/content rw) | VERIFIED |
| §14-06 | Staff role: module admin (Hush / Glow) | module | same | same | same | — | same | `hush_admin`, `glow_admin` | VERIFIED |
| §14-07 | Staff role: finance | platform | same | same | same | — | same | `finance_admin` | VERIFIED |
| §14-08 | Staff role: moderation | platform/zone | same | same | same | — | same | `moderator` | VERIFIED |
| §14-09 | Staff role: support | platform/zone | same | same | same | — | same | `support`, `support_manager` | VERIFIED |
| §14-10 | Staff role: translator | languages only | — | — | — | needs `languages.*` area | — | **no translator role; no languages permission area** | MISSING → perms.py is held by dendo-01 (#215); requested. BLOCKER B-14-2 |
| §14-11 | Staff role: campaign reviewer | Reach review only | — | `/admin/campaigns/{id}/review` | — | review only, no spend/policy edit | — | only `ads_manager` (marketing rw incl. policy) exists | PARTIAL → narrower `campaign_reviewer` requested from dendo-01. B-14-2 |
| §14-12 | Staff role: auditor | platform | same | same | same | every `.read` | existing | `auditor` = all `.read` | VERIFIED |
| §14-13 | Staff role: read-only (non-audit) | platform | — | — | — | `.read` minus audit/security/finance | — | auditor covers read-all incl. audit; no limited read-only | PARTIAL → requested from dendo-01. B-14-2 |
| §14-14 | Vibe Pulse = measured only (no invented numbers) | platform | `#/pulse` | `/admin/pulse/overview` | daily KV totals + live queries | analytics.read | existing `test_pulse*` | `pulse.py`: every figure is a DB count/percentile or aggregate telemetry; no constants or random values found (grep) | VERIFIED |
