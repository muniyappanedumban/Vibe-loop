# Social spec §20: admin sections A–J, mapped onto the EXISTING admin (vlq #339, vibeloop1, 29 Nov 2026)
Rule: no new admin pages for these. Each section is a set of existing pages and switches, shown under vibeloop4's
§05 nav groups (#309, admin/src/nav.ts). Every switch below is a `features.*` key: Feature Dials / All Switches,
the per-key registry (PR #496: modes ON/OFF/READ_ONLY/MAINTENANCE, holds, rollouts, inspector).

| § | Section | Nav group | Existing admin page(s) | Switch / settings | Status |
|---|---|---|---|---|---|
| A | Media (downloads, UHD) | Glow | All Switches; Media Presets (pages/MediaPresets) | features.mediaDownloads; per-post author opt-in; UHD/clean/repost SKUs in Price Book | BUILT (#325 + #339); no dedicated page needed |
| B | Watermark | Glow | Price Book (watermark-free SKU, proposed/off) | burned-in copies by the render worker (#339) | BUILT. Pricing wording is an OWNER decision (see the note below) |
| C | Moments (Zap) | Hush | User App Settings; Screen Switches | features.snaps / momentCards; durations within admin limits (#335) | BUILT on branches |
| D | Filters / lenses | Design Studio | Filter Presets (MediaPresets) | presets per zone; magic filters #329 | BUILT; #329 in progress |
| E | Follow / friendship | Users & Orgs | User App Settings (followRequests, friends) | features.followRequests; whoCanMessage | BUILT |
| F | Chat | Hush | User App Settings (Hush), Hush & Hoods | hushSettings, chatLock, whoCanMessage, messageInfo | BUILT |
| G | Profile / Passport | Glow | All Switches | features.creatorPassport (OFF); pro profile publish approval (#277) | BUILT; no page beyond the switch |
| H | Subscriptions | Pricing & Finance | User App Settings; Work Pricing; plans (#319) | plans off by default, trials, per-feature entitlements (#336) | BUILT on branches |
| I | Sharing / deep links | Websites | Websites (#310); All Switches | SITE_URL (deploy), /links/resolve (#339), public site sections (#341) | BUILT |
| J | Location | India & Zones | Maps & Location; India Locations | places, orbit (opt-in), radius/polygon ad targeting (#346) | BUILT |

CORRECTION 29 Nov: this map was made by searching names, not by using each control. mediaDownloads (A) and creatorPassport (G) had NO control in
admin/src, and the Switchboard list was hand-typed, so new keys could be missing or read ON while OFF. Fixed by vibeloop5's #375
(task/admin-remarks-dendo-80, not merged yet). BUILT below means code exists on a branch, not that it was tested in admin.
Gaps found while mapping: none known to need a NEW page. Two items depend on the owner:
1. B: what the paid "watermark-free" download sells (vibeloop3's review of #339). Either (a) keep every original private
   when downloads are on and show a reduced/lightly-marked public copy, or (b) describe it honestly as
   "a clean copy of what's shown, without the label". The SKU stays proposed/OFF until decided.
2. Revenue rows (spec §21) live in Revenue Pulse, being rebuilt with real INR data in vibeloop5's #375.
