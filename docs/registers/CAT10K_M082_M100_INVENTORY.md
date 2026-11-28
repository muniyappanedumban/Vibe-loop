# CAT10K modules M082–M100 — inventory (vlq #264, vibeloop4, 28 Nov 2026)

Section-level check of the 190 catalogue sections against develop and open PRs (each section's 10 patterns share its status).
Totals: **34 EXISTS · 57 PARTIAL · 81 MISSING · 1 DUPLICATE · 17 N-A** (M088 developer tools and M090 data migrations are
developer/ops work, not user features; M091.A09 appearance is already local). Corrections found while building are noted.

Built in this branch (batch 1, M099 Creator safety — behind `catalog10k.require_on(…, "glow")`):
- M099.A01 Comment filter — was EXISTS (comment guard words in `main.py` comment POST); now editable in `/me/creator-safety`
- M099.A02 Mention permission — everyone / people I follow / nobody, enforced in `social_notify.mentions`
- M099.A08 Comment slow mode — per-creator gap, 429 + Retry-After in the comment POST (author exempt)
- M099.A09 Safety tips — `GET /safety/tips` (admin-editable via `safety.tips`) + app screen
- M099.A10 Safety digest — `GET /me/safety-digest` (held comments, blocked, restricted, reports filed, last 7 days)
- App: `CreatorSafety` screen (rows hidden when switched off)

Batch 2 (M092 Recovery, app side; client reads `catalog.off` through `mobile/src/lib/catalog10k.ts`):
- M092.A01 Crash report consent — crash reporter now honours a device switch (was always on)
- M092.A09 Last successful sync — shown to the person
- M092.A10 Troubleshooting bundle — app version, platform, server, last sync, push test; share with support
- App: `Diagnostics` screen

Batch 3 (M083 Community discovery, Hush; kv only, no migration; region tags stay in vibeloop2's #391):
- M083.A02 Topic tags · M083.A03 Directory (search + filters) · M083.A05 New member guide · M083.A07 Language filter · M083.A09 Save community
- API `/towns/{tid}/meta`, `/towns/discover`, `/towns/tags`, `/towns/{tid}/welcome`, `/me/saved-hoods`; app `HoodDiscover`

Batch 4 (preferences):
- M098.A06 Autoplay — always / Wi-Fi only / never, synced; VideoClip shows tap-to-play when autoplay isn't allowed
- M098.A10 Preference export (also covers M095.A03, M091.A06) — `GET /me/preferences/export`
- M100.A09 Reset notifications — `POST /me/notifications/reset`
- M097.A05 Time format (automatic / 12-hour / 24-hour, applied centrally to every time shown) · M097.A09 Clipboard timeout (recovery codes, UPI ids)
- App: `MediaPrefs` screen. (Feed density added in batch 11.)

Known overlaps to resolve rather than rebuild: M086.A03 notification pause has three mechanisms (wellbeing quietMode, push
quietHours, Night Owl). Skipped because others own them: vibeloop5 #266–#270 (curated-100 batch 1), theme/appearance
(vibeloop3 #257/#423), content-prefs app UI (#312/#316), help screens (#345/#348).



Batch 6 (M082 Feedback — idea board):
- A01 in-app suggestion · A02 feature-request vote · A05 status · A06 idea board · A07 follow-up (author notified of status) · A08 privacy (first name only) · A09 history (`/me/ideas`)
- Staff: status + merge duplicates (`/admin/ideas/*`, perm support); admin page *Ideas Desk*; app `IdeaBoard`

Batch 7 (M086 Digital wellbeing, on top of routes_wellbeing):
- A04 Focus streak (days in a row within your own limit) · A07 Mindful pause (5-second breathing moment on app open, skippable) · A08 Balance report (this week vs last week)
- App: `Balance` screen + `MindfulPause` on Glow Home

Batch 8 (M084 Study tools):
- A04 Flashcard note (own cards, or made from a Study Note you can see) · A08 Progress (stages, mastered, reviews this week) · A09 Revision reminder (one notice a day at your hour when cards are due; background loop "study")
- Spaced repetition (Leitner 1/2/4/8/16/32 days); app `Flashcards`

Batch 9:
- M100.A01 Important digest — the stored `digest: daily` preference now sends ONE evening notice (20:00 local) summing up unread activity; nothing when nothing is unread; background loop "digest"; preview `/me/digest/preview`
- M093.A07 Voice speed (Read aloud in chats) · M093.A06 Caption background (as posted / solid / see-through / none) — `/me/a11y-prefs`, applied in Chats and VideoClip captions

Batch 10:
- M094.A02 Quick note (also EM-14-004 Vibe Note reminders) — private notes, pin, search, reminder notice when due (loop "notes"); app `QuickNotes`
- M092.A04 Restore last tab — reopening the app returns to the tab you were on (not when a link opened something else)

Batch 11:
- M095.A04 Media export selection — `GET /me/export/media?kinds=&fromMs=&toMs=` lists your own uploads by kind/date with total size (snaps never listed); app card "Download my media"
- M098.A07 Feed density — comfortable / compact (tighter Drop cards and action row on Glow Home)

Batch 12:
- M092.A05 Safe mode — two crashes in a row before 30 s of use → next launch skips the server theme and optional extras (mindful pause), with a banner to turn it off; a clean 30-second run resets it

Batch 13:
- M083.A08 Hood activity digest — `/me/hood-digest` (messages, board posts, new members in Hoods you're in or saved) + folded into the evening digest; card in `HoodDiscover`
- M082.A04 Screenshot consent — ideas can carry a screenshot only with explicit consent; staff-only (`/admin/ideas`), never public

Batch 14:
- M097.A07 Default share target (press and hold a chat in "share to chat") · M097.A08 Recent share targets (last 8 first) — device-local per account

Batch 15:
- M089.A10 Error catalogue — every error keeps its text and adds a stable `code` (auth_required, feature_off, rate_limited, invalid, step_up_required, …); `GET /errors/catalog` explains each and what the app should do. Full suite 858 passed

Batch 16:
- M093.A01 Focus ring — clear keyboard focus outline on the web app (:focus-visible), switchable
- M093.A04 Form error summary — `FormErrors` lists every server-side problem at the top (422 field list or message), announced to screen readers; used in Ideas and Flashcards forms

Batch 17:
- M087.A03 Confetti toggle — a short, motion-safe burst when you finish all due flashcards; on/off in Media & preferences (`/me/a11y-prefs` confetti); never shown with Reduce Motion

Batch 18:
- M095.A08 Backup reminder — monthly / every 3 months a notice to download your data (runs in the digest loop); setting in Media & preferences

## Still open in M082–M100 (nothing dropped — each is either queued here or owned elsewhere)
Queued (no paid provider needed): M087.A04 haptic feedback · M087.A05 daily theme tip · M091.A02 optional cloud sync (appearance) ·
M095.A07 sync preference (every preference is already server-synced per account — a per-device opt-out only if asked) ·
M098.A04 preferred media (a ranking signal → feed/ranking owners, FSI-4) · M087.A05 daily theme tip + M091.A02 appearance cloud sync (wait for user theming #423, vibeloop3).
Already exists (no build): M094.A09 favourite chat = chat pin (`conv.state.pinned`).
Owned by vibeloop5 (EM-18/EM-14, agreed 28 Nov): data saver / "Vibe Lite" mode — reuses `/me/media-prefs`.
Owned by other open PRs (do not duplicate): M094.A03 quick photo + A04 quick voice built in Vibe Tap (#338, vibeloop2); A05 quick receipt has no target screen yet; QuickNotes tap added once this branch merges · M087.A06 wallpapers (#423) · M087.A08 seasonal icons (#360) · M093.A09/A10 contrast +
accessible preset (#333) · M098.A05 sensitive-media blur (#392) · M099.A07 post audience preview (#365/#366) · M096 premium
entitlements (needs subscription plans #317) · M088/M090 developer/ops tooling (N-A).
