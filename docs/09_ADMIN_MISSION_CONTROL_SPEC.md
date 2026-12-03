# 09 · Admin console (Mission Control)

Status as of 26 Nov 2026, develop @ c8b5174. The React admin console in `admin/src`, its page list, who can open each
page and the server-side role matrix. Status words: VERIFIED / IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / UNKNOWN.
Moderation procedures are in `docs/22_TRUST_SAFETY_OPERATIONS.md`, security/privacy controls in
`docs/26_SECURITY_PRIVACY_COMPLIANCE.md`, runbooks in `docs/27_RUNBOOKS_INCIDENT_RESPONSE.md`. Not repeated here.

## 1. How it is built

- One large file: `admin/src/App.tsx` (2,831 lines) holds almost every page. Only five live in `admin/src/pages/`:
  `BiPage.tsx`, `Location.tsx`, `Sounds.tsx`, `UserAppSettings.tsx`, `Vitals.tsx`.
- Hash routing: `#/<slug>`; unknown slugs fall back to `dashboard` (`App.tsx` line 61).
- On load the console calls `GET /admin/me/permissions` (`backend/app/routes_roles.py`) and hides pages the role can't
  read (`App.tsx` lines 2464–2466). Opening a hidden slug directly shows "No access … Ask the owner to grant it in the
  Role Matrix" (line 2489). The client check is cosmetic; the API enforces `perm()` on every admin route
  (`backend/app/perms.py`).
- A small "demo-only state (abuse rules / flagged accounts)" still lives in the client (`App.tsx` line 20). PARTIAL.

## 2. Pages and the permission each needs

From `PAGES` (`App.tsx` lines 23–33), `PAGE_PERM` (lines 36–44) and `NAV_HEADINGS` (line 48). A heading starts at the
slug it is keyed on. "open" = not in `PAGE_PERM`, so any staff role sees it. Per-page status is
IMPLEMENTED_NOT_VERIFIED unless stated; no page was exercised for this doc.

**(no heading — overview)**

| Slug | Label | Perm |
|---|---|---|
| dashboard | Mission Control | open |
| users | Members | users.read |
| moderation | Mod Queue | moderation.read |
| payouts | Cashouts | finance.read |
| health | Vitals | ops.read |
| costs | What VibeLoop costs | finance.read |
| flags | Switchboard | config.read |
| audit | Paper Trail | audit.read |
| privacy | Privacy Desk | privacy.read |
| abuse | Spam Shield | security.read |
| appeals / scan / incidents / extras | Appeals / Scan Queue / Incidents / Extras | moderation.read |
| revenue | Revenue Pulse | finance.read |
| analytics / bi | Pulse Analytics / Business Intel | analytics.read |
| sounds | Sound Library | content.read |
| location | Maps & Location | privacy.read |
| announcements | Megaphone | content.read |
| roles | Role Matrix | roles.read |

**App control:** navigation (Nav Builder), themes (Theme Studio), userapp (User App Settings), switches (All
Switches), screens (Screen Switches), limits (Feature Dials), zones (Zones), slabs (Tiers), languages (Lingo),
preview (Preview Room) — all `config.read`.

**Identity & chat:** otp (Login Watch), identity (ID Desk), chat (Hush & Hoods) — all `security.read`.

**Live & reach:** realtime (Realtime Monitor), render (Render Queue), calls (Call Log), push (Push Center) —
`ops.read`; e2ee (E2EE & Keys) — `security.read`.

**Money & growth:** finance (Finance Centre), cashflow (Cash Flow), refunds (Refund Desk), recon (Reconcile), money
(Money switches), plans (Backstage Pass), countries (Country pricing), stash (Stash) — `finance.read`; boosts
(Boosts) — `marketing.read`; plugs (Plugs) — `config.read`.

**Brand & community:** promos (Promos) — `marketing.read`; uploads (Uploads) — `ops.read`.

**Content & trust:** pages (Page Studio), blog (The Loopdown / Fresh Wire) — `content.read`; reviews (Reviews Desk),
speakup (Speak Up Desk) — `support.read`; copyright (Copyright Desk), stickers (Sticker Watch) — `moderation.read`.

**Platform:** settings (Control Room), emoji (VibeMoji Vault) — `config.read`; search (Seek) — `users.read`;
features (What's In), learn (Level Up) — open.

Total: 61 entries in `PAGES` (counted at c8b5174; #104 and #109 add Earn & Books and Channels); 3 open (dashboard, features, learn).

## 3. Role matrix (`backend/app/perms.py`)

- Areas: users, moderation, content, support, finance, marketing, config, security, privacy, ops, audit, analytics,
  roles. `audit`, `analytics`, `roles` are read-only; the rest have `.read` and `.write`.
- `owner` holds everything plus `roles.manage` (not grantable). Only the owner edits the matrix
  (`PUT /admin/roles/{role}`, `POST /admin/roles/{role}/reset` in `routes_roles.py`). Edits are stored in `staff_roles`;
  otherwise `DEFAULT_MATRIX` applies. Legacy role `admin` maps to `super_admin`.
- `security.granularRoles` off → every non-owner staff check fails ("Staff roles are switched off — owner only").
- `security.staffMfaRequired` on → staff without TOTP get 403 on every admin route.
- `perm("area")` = read for GET/HEAD, write otherwise.

Default grants (`DEFAULT_MATRIX`; rw = read + write):

| Role | Grants |
|---|---|
| super_admin | all permissions |
| ops_admin | rw config, ops, content; read users, moderation, support, analytics, audit |
| moderator | rw moderation; read users, content, support |
| security_admin | rw security, privacy, users; read moderation, ops, audit |
| finance_admin | rw finance; read users, analytics, audit, marketing |
| marketing_admin | rw marketing, content; read analytics, users |
| analyst | read analytics, users, finance, moderation, ops |
| support | rw support; read users, moderation, privacy, content |

Consequence worth noting: under defaults, `analyst` and `support` see no `config.*` pages; `moderator` cannot open
`location` (privacy.read) or `abuse` (security.read).

## 4. What each group does (short)

| Group | Purpose | Detail lives in |
|---|---|---|
| Overview | Members, moderation queues, cashouts, health, audit, privacy, roles | docs 22, 26 |
| App control | Remote config: nav, themes, user-app settings, switches, dials, zones, tiers, languages, preview | `admin/src/pages/UserAppSettings.tsx` |
| Identity & chat | OTP/login monitoring, ID verification, Hush and Hoods oversight | docs 19, 26 |
| Live & reach | Realtime, render, calls, push, E2EE keys | docs 27, `RUNBOOK.md` |
| Money & growth | Finance, refunds, reconciliation, plans, pricing, house Boosts, integrations (Plugs) | docs 16, 17, 15 |
| Brand & community | Promos, uploads | — |
| Content & trust | CMS pages/blog (feed `/_site`, see `docs/SEO_GEO.md`), reviews, Speak Up, copyright, stickers | doc 22 |
| Platform | Control room, emoji, search, release notes, learning | — |

## 5. Known gaps

| Gap | Status |
|---|---|
| No pages for Adworks: advertiser verification, campaign/creative review, brand safety, ad invoices, GST — APIs exist (`docs/08_ADVERTISER_PORTAL_SPEC.md`) | MISSING |
| No `AdsManager*` page in `admin/src/pages/` | MISSING |
| Client-side demo state for abuse rules / flagged accounts (`App.tsx` line 20) | PARTIAL |
| Page-level gating only checks `.read`; write buttons rely on API 403s. UNKNOWN whether every page hides write controls via `PermCtx` | UNKNOWN |
| `App.tsx` as a 2.8k-line monolith; only 5 pages split out | PARTIAL (maintainability) |
| `PAGE_PERM` "mirrors the server's perm() checks" (comment line 35) — no automated test found tying the two | UNKNOWN |
| Admin e2e/browser test coverage | UNKNOWN; see `docs/28_TEST_STRATEGY_AND_RESULTS.md` |
