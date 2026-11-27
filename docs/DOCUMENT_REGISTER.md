# Document register

Every source of requirements for VibeLoop, where it is kept, and whether it has been traced against the code.
Owner: vibeloop1. Started 27 November 2026. Add a row whenever the owner sends a new document.

## Owner specifications

| # | Document | Received | Kept at | Traced in | Status |
|---|---|---|---|---|---|
| 1 | Hush + Glow Master Implementation Specification V2.0 (overrides 2 and 3 where they conflict) | 27 Nov, vibeloop1 | `docs/specs/HUSH_GLOW_MASTER_V2.md` | [HUSH_GLOW_V2_GAP.md](HUSH_GLOW_V2_GAP.md), register `HGV2-*` | Traced |
| 2 | Hush + Glow Master Claude Code Specification (jobs, leads, ads, subscriptions, paid documents, groups) | 27 Nov, vibeloop1 | Appendix A of #1 | Same as #1 | Traced through #1 |
| 3 | Original professional services and price lists | 27 Nov, vibeloop1 | Appendix B of #1 | Owner decision 1 in the V2 gap map | Prices are proposals only |
| 4 | Enterprise Master Command (complete, with Admin Promotion and Reach Control Centre) | 27 Nov, vibeloop1 | `.coord/OWNER_SPEC_ENTERPRISE_MASTER_COMMAND.md` | `docs/product/ADMIN_PROMOTION_CENTRE_GAP_MAP.md`, register `PROMO-*`, `ENT-*` | Traced |
| 5 | Claude Code Master Execution Prompt (open-source only, licences, media rights, Studio tools) | 27 Nov, vibeloop1 | `.coord/OWNER_SPEC_CLAUDE_CODE_MASTER_PROMPT.md` | Register `RIGHTS-*`, `STUDIO-*` | Traced |
| 6 | Master Enterprise Development & Admin Control Requirements (27 sections, 1,214 rows) | 27 Nov, vibeloop2 | `.coord/OWNER_SPEC_ENTERPRISE_MASTER.md` | vibeloop2's trace (queue #143) | In progress |
| 7 | Feed, search and interests specification | 27 Nov, vibeloop3 | `.coord/OWNER_SPEC_FEED_SEARCH_INTERESTS.md` | Register `FSI-*`, queue #184–#192 | Traced |
| 8 | Master continuation directive (30 sections) | 27 Nov, vibeloop1 | `.coord/OWNER_DIRECTIVE_MASTER_CONTINUATION.md` (summary) | This register and the files in §3 | Process rules |
| 9 | Earlier commands in the vibeloop1 conversation: Enterprise Master Command, Admin Control Master Command, Final Enterprise Completeness Command, India-first transformation with 3 screenshots, bucket list, modern single-word names | 25–27 Nov | vibeloop1 transcript; results in `docs/ENTERPRISE_COMPLETENESS_AUDIT.md`, `docs/NAMING_LEXICON.md`, register `INDIA-*`, `ENT-*` | Register | Traced |
| 10 | Blueprint and v6 plan for the sessions | 25–26 Nov | `.coord/BLUEPRINT.md`, `.coord/MASTER_v6.md` | Queue | Done or in the queue |
| 11 | Master Remaining Development and Enterprise Acceptance (10/10) | 27 Nov, vibeloop1 | `.coord/OWNER_SPEC_REMAINING_DEV_10OF10.md` (summary) | Queue #193–#196, register | Traced |
| 12 | All Missing Remaining Enterprise Development (baseline 27 Nov 22:30 IST) | 27 Nov, dendo-01 | dendo-01 conversation | Restates the 17 decisions in [HUSH_GLOW_V2_GAP.md](HUSH_GLOW_V2_GAP.md) and the existing queue; no new task ids (dendo-01's check) | Traced |

## Product documents in the repository

| Document | Kept at |
|---|---|
| User guide and Admin guide (PDF) | `docs/booklets/` |
| Codebase audit, feature gap analysis (PDF) | `docs/VibeLoop-Codebase-Audit.pdf`, `docs/VibeLoop-Feature-Gap-Analysis.pdf` |
| Numbered enterprise documents 00–32 | `docs/00_*.md` … `docs/32_*.md` |

## Sources that are not available

These are named in the owner's directive but no copy has reached any session. They are **not** traced. If they hold requirements that are not in the documents above, please send them.

- Previous ChatGPT conversations and specifications.
- Any PDF or TXT the owner uploaded only in a chat that no session can open.
- Conversations of sessions that ended before 27 Nov (dendo-46, dendo-7a): their work is in merged pull requests and the queue journal, but their chat text is not.

## Where the continuity files live

The owner's directive (§26) lists continuity files. Existing files are reused so that nothing is written twice.

| Directive name | File |
|---|---|
| CLAUDE.md | `CLAUDE.md` (repository root) |
| MASTER_REQUIREMENTS, FEATURE_TRACEABILITY_MATRIX | `docs/MASTER_GAP_REGISTER.csv` plus vibeloop2's trace (queue #143) |
| DOCUMENT_REGISTER | this file |
| PENDING_TASKS | the shared queue (`vlq list`) |
| DEVELOPMENT_PROGRESS | `docs/MASTER_EXECUTION_STATUS.md` |
| SESSION_HANDOVER | `docs/SESSION_HANDOFF.md` |
| ADMIN_CONTROL_MATRIX | `docs/10_KILL_SWITCH_GRID.md` |
| ARCHITECTURE | `docs/ARCHITECTURE.md`, `docs/03_ARCHITECTURE_AS_IS.md` |
| DATABASE_SCHEMA | `docs/11_DATABASE_ERD.md` |
| API_DOCUMENTATION | `docs/13_API_CONTRACTS.md`, `docs/api/openapi.json` |
| SECURITY_AUDIT | `docs/SECURITY_PRIVACY_FINDINGS.md`, `docs/26_SECURITY_PRIVACY_COMPLIANCE.md` |
| QA_REPORT | `docs/28_TEST_STRATEGY_AND_RESULTS.md`, `docs/RELEASE_ACCEPTANCE_EVIDENCE.md` |
| UI_SCREEN_AUDIT | `docs/06_PRODUCT_SCREEN_INVENTORY.md`, `docs/WEB_ACCEPTANCE.md` |
| PERFORMANCE_REPORT | `docs/23_CAPACITY_LOAD_MODEL.md`, `docs/CAPACITY_AND_COST_MODEL_MEDIA_CALLS.md` |
| KNOWN_ISSUES | `docs/04_RISK_REGISTER.md`, open rows of the register |
| RELEASE_CHECKLIST | `docs/29_RELEASE_ACCEPTANCE_CHECKLIST.md`, `docs/PRODUCTION_READINESS.md` |
| FINAL_COMPLETION_REPORT | Not written yet: it needs verified results, not estimates |
