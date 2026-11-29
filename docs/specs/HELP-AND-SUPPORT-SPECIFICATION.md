# Help and support specification (EM-26-009)

This describes the help and support system as the code builds it. The source of truth is the module docstrings listed below; this page summarises them. Status is as of 2026-11-28. "PR" means the code is written and waiting for CI to merge into develop.

| Part | Module | Status |
|---|---|---|
| Targeted help pages and verified contacts (HGV2-06) | `backend/app/support_help.py` | on develop |
| Help centre: hours, search, popular, votes, categories (EM-06/08) | `backend/app/help_center.py` | PR #343, app #345 |
| Vibe Desk support tickets (EM-07) | `backend/app/support_desk.py` | PR #337, app #348 |
| Ticket rating | `routes_speakup.py` `POST /speakup/{id}/rate` | PR #339 |
| Grievance redressal (IT Rules 2021) | `routes_speakup.py`, `grievance_desk.py` | on develop |
| Saathi help assistant (EM-09) | `backend/app/assistant.py` | PR #367, app #371 |

## 1. Help content
- Articles are CMS pages (`routes_pages.py`, kinds faq / guide / page), versioned in `page_versions`. There is one CMS and no separate help store.
- **Targeting:** KV `help/rules:<slug>` sets platforms, modes (general / professional / company), languages, states, districts, app-version range, a schedule, and a national fallback slug.
  - A page without rules is national.
  - A matching targeted page replaces its fallback. A non-matching page is hidden and its fallback shows instead.
- **Extras:** categories, related articles, actions and the welcome message are stored in KV (`help/meta:<slug>`).
- **Search:** covers title, summary, body and FAQ answers. Searches with no result are counted without user ids, so staff can see what is missing.
- **Popular and votes:** views are counted when an article is opened. Each person gets one helpful/not-helpful vote and can change it.
- **Preview:** `GET /admin/help/preview` shows what a given context would see, including marked drafts.
- **Not yet:** inline images or video inside the article body (EM-08-005). Only a cover image is supported.

## 2. Contacts
- Hush, Glow, professional and grievance contacts are configured by admins (`/admin/support/contacts`).
- Channels that aren't configured are hidden. The code never invents an address; the real addresses come from the owner.

## 3. Support hours and availability
- Stored in KV `support/hours`, Asia/Kolkata by default.
- Settings cover default days and hours, overrides per department / language / state / city, holidays (public or festival), special days, temporary closure, emergency availability, AI availability, and response-time estimates.
- `GET /support/availability` returns one of `available`, `limited`, `closed`, `holiday` or `temporarily_closed`, with today's hours, the next opening, the estimated response time, and maintenance state from the app config.

## 4. Tickets (Vibe Desk)
- There is one ticket system, `speakup_tickets`. A support ticket is a Speak Up ticket with a support category, plus KV `ticketMeta:<id>` (module, subject, department, rating, merge/link).
- **Statuses:** open, assigned, reviewing, waiting (for the user), internal, escalated, actioned (resolved), closed, reopened.
- **Users can:**
  - create a ticket with their own uploads only (images, documents, voice);
  - reply;
  - reopen within 7 days of resolution;
  - escalate once, if the ticket has been open more than 48 hours.
- **Staff** need the `support` permission, and every action is audited. Staff can:
  - set departments and routing rules (first match wins: category, module, keyword);
  - work a queue per department and status;
  - send public replies or internal notes;
  - use canned replies with per-language text (`grievance_desk`);
  - merge and link tickets;
  - run reports per agent (resolved, first response, resolution time, rating).
- **Duplicates:** a new ticket from the same person, in the same category, with a similar subject open in the last 7 days, is flagged `possibleDuplicateOf`.
- **Privacy:** a ticket holds only what the person sent. Tickets give staff no access to that person's chats or Hush messages.

## 5. Grievance redressal
- Speak Up acknowledges and resolves grievances within the timelines set in `routes_speakup.py`, and the Grievance Desk is the admin page for it.
- The legal wording and the Grievance Officer's details must come from the owner or counsel. This document does not set them.

## 6. Assistant hand-off
Saathi (section 2 of the AI and voice spec) can turn a conversation into a ticket with the transcript, but only after the person explicitly consents (`POST /assistant/conversations/{id}/handover {consent: true}`).

## 7. Open items
- Inline media in help articles (EM-08-005).
- Real support addresses and hours. These are owner settings and must not be hard-coded.
- Merging PRs #337, #339, #343, #345, #348, #367 and #371, which is blocked by CI billing.
