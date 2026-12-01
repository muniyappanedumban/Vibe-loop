# CAT10K modules M001–M010 (themes & appearance) — inventory

vlq #259, vibeloop3, 28 Nov 2026. Area level (10 areas × 10 modules); every area's 10 patterns (quick toggle … admin policy) follow its area status unless noted. IDs: `item_id(m, a, p)` = (m-1)·100 + (a-1)·10 + p.
Status: **EXISTS** on develop · **IN_PR** written, open PR · **PARTIAL** · **MISSING** · **N-A** not something the app can or should do · **DUP** same capability as another area (registered once).

| Area | Status | Where / why |
| --- | --- | --- |
| **M001 Hush and Glow themes** | | |
| System default | EXISTS + IN_PR | #161 appearance; per module in #423 |
| Light / Dark | EXISTS + IN_PR | #161, per module #423 |
| AMOLED | IN_PR | #423 pure-black variant, admin can hide |
| Plain mode | DUP | = "plain" wallpaper + light theme (#423) |
| Adaptive mode | IN_PR | #423 "schedule" (dark between admin hours) |
| Both light / Both dark / Hush dark Glow light / Hush light Glow dark | IN_PR | #423 one-tap looks + per-module choice |
| **M002 Hush appearance / M003 Glow appearance** | | |
| Background palette, Accent palette | EXISTS | Theme Studio presets + colours per module (config_resolver THEME_PRESETS) — admin-set, not per user |
| Typography | IN_PR | #360 typography tokens (admin) / #363 app side (vibeloop2) |
| Icon style | IN_PR | #360 iconStyle/iconSize tokens |
| Navigation style | EXISTS | NAV_STYLES (config_resolver) |
| Message surfaces | IN_PR | #360 bubble/card tokens; per-chat bubble themes EXISTS (BUBBLE_THEMES) |
| Wallpaper | IN_PR (Hush) · MISSING (Glow) | #423 chat wallpapers; Glow has no chat surface to put one on — Glow "home background" is M006 Home wallpaper |
| Layout density | EXISTS | theme density in Theme Studio |
| Motion setting | EXISTS | Reduce Motion (EM-18-025) |
| Theme reset | IN_PR | #423: Appearance → Reset looks to default (modes, AMOLED, keyboard, Glow home background, every chat's wallpaper + bubble) |
| **M004 Mixed themes** | | |
| Cross-app pairing, Separate wallpapers | IN_PR | #423 split modes; wallpapers are Hush-only |
| Shared accent | EXISTS | admin theme layers |
| Theme preview | IN_PR | admin Preview Room EXISTS; #423: user picks a look → side-by-side Glow / Hush preview → Apply or Cancel |
| Per-app schedule | IN_PR | #423 schedule mode per module |
| Per-app contrast | IN_PR | #333 high contrast (vibeloop2) — global, not per app |
| Per-app font scale | IN_PR | #333 text size — global |
| Per-app motion | DUP | Reduce Motion is OS/app-wide by design (accessibility) |
| Pairing favorites / reset | MISSING | low value — skip unless asked |
| **M005 Color studio** (Primary … Error) | EXISTS (admin) | Theme Studio colour keys + WCAG check; #360 adds border/button; per-user colour studio IN_PR #423 (vlq #296): bg/cards/text/buttons/highlights per app, WCAG AA refused or auto-fixed, switch off by default |
| **M006 Wallpaper studio** | | |
| Chat wallpaper, Gradient, Solid color, Photo | IN_PR | #423 |
| Group / Contact wallpaper | DUP | groups and DMs are chats → per-chat wallpaper (#423) |
| Home wallpaper | IN_PR | #423: Glow home background (presets, colours, own photo kept on the device) |
| Profile cover | EXISTS | profile cover photo (Cover Space) |
| Pattern / Seasonal | PARTIAL | admin presets can be pattern images; seasonal = #360 scheduled festival themes |
| **M007 Chat design** | | |
| Sent / Received bubble | EXISTS | per-chat bubble themes + CC tokens |
| Reply bubble, Quoted message, System notice, Reaction chip, Attachment card, Voice card, Link preview, Date separator | EXISTS (fixed design) | rendered in Chats.tsx; not individually themeable — admin tokens in #360 cover colours; per-element user styling = N-A (consistency/accessibility) |
| **M008 Typography** (fonts, size, weight, spacing, scaling) | IN_PR / PARTIAL | #360 tokens (admin) + #333 text size (user); custom fonts per element = N-A (Indic font coverage must stay system) |
| **M009 Keyboard** | | |
| Keyboard color / Background | IN_PR | #423 keyboard look light/dark (iOS) |
| Key shape, Key border, Key size, Keyboard height, Number row, One-handed layout, Haptic setting | N-A | the system keyboard (Gboard / iOS) owns these; VibeLoop does not ship an input method |
| Toolbar | EXISTS | composer toolbar (emoji, attach, voice) in Hush |
| **M010 Theme library** | | |
| Browse / Preview / Favorite / Collections / Search / Tags | PARTIAL | admin presets are the library; share-by-code with preview IN_PR #423; public browse/search/favourites MISSING (needs discovery + moderation scale — later) |
| Creator profile, Import, Export, Report theme | IN_PR (Import/Export/Report) · MISSING (Creator profile) | #423 (vlq #296): publish → code, import with preview, report → Speak Up ticket, staff hide everywhere, per-person limit, erased with the account |

## Build next (vibeloop3, small, real behaviour only)
1. ~~Theme reset~~ and 2. ~~Glow home wallpaper~~ — done in #423.
3. ~~Theme preview~~ — done in #423.

## Owner decision (28 Nov, via vibeloop1): yes to the colour studio and shareable themes — built in #423 (vlq #296).
