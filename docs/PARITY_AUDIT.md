# Parity audit vs Instagram / WhatsApp / Snapchat (vlq #75 GAP-1)

Status as of 26 Nov 2026, develop @ 74b83d8 + this PR. Each item was checked in the code. Status words: DONE (built, API + app) /
PARTIAL / MISSING / IN PR (built, PR open).

| # | Feature (where others have it) | VibeLoop evidence | Status |
|---|---|---|---|
| 1 | Friend location map (Snap Map) | Orbit Map: `routes_orbit.py`, `Orbit` screen. Opt-in, time-limited, approximate by default. `features.orbit` is **off** until privacy sign-off | DONE (switched off) |
| 2 | Streaks (Snapchat) | Hush Extra "Chat Streak" (`addons.hush.chatStreak`), Glow "Streak Garden" with freeze tokens | DONE |
| 3 | Disappearing messages per chat (WhatsApp) | `Conv.fade_sec` (fade chat), `features.fadeChat`; view-once Snaps | DONE |
| 4 | Message reactions | `POST /messages/{mid}/react` | DONE |
| 5 | Reply / quote | Chat reply (`ref`), shown in the app (`Chats.tsx`) | DONE |
| 6 | Forward | `POST /messages/{mid}/forward` | DONE |
| 7 | Edit message | `PATCH /messages/{mid}` (own messages) | DONE |
| 8 | Delete for everyone | `DELETE /messages/{mid}` (unsend within `limits.undoWindowMin`) | DONE (time-boxed, like WhatsApp) |
| 9 | Delete for me | vibeloop2 V7-CHAT (PR #75) | IN PR |
| 10 | Pin / star messages | `POST /messages/{mid}/pin`, `/star`, Star Box | DONE |
| 11 | Communities with rooms (WhatsApp Communities, Discord) | Hoods: `/towns`, rooms (`/towns/{id}/channels`), roles, approvals, rules, bans (Hood Watch) | DONE |
| 12 | **Broadcast channels** (WhatsApp Channels, Instagram broadcast channels, Telegram channels) | **This PR:** `routes_channels.py` + `models_channels.py` (migration `c7e1a3f5b9d2`), app screens `Channels` / `Channel` (entry: Hoods → speaker icon). The owner posts; subscribers read, react (6 emoji) and mute; public or private; notices to unmuted subscribers; staff suspend; no ads; `features.broadcastChannels` | DONE (this PR) |
| 13 | Status privacy lists (WhatsApp "My contacts except…") | Moods audience friends / close / public / selected + hide-from (Mood Circle, #46) | DONE |
| 14 | Close Friends (Instagram) | Moods audience `close` (`Friend.close`), Personas Inner Circle face, post audience `circle` | DONE |
| 15 | Collab posts (Instagram) | `Post.collab` (co-creator @ID), Vouches | DONE (single co-creator) |
| 16 | Remix / Duet (Instagram, TikTok) | Only the text "Remix Relay" add-on. No video remix or duet | MISSING. Needs the render worker (side-by-side FFmpeg compose) and is folded into Cutroom vlq #49 |
| 17 | Trending audio (Reels) | Sound library ranked by uses; trending sounds in vibeloop1 PR #79 | IN PR |
| 18 | Notes (Instagram: 60-character note above the inbox for 24 h) | Moods cover the content (text/emoji status with expiry and audience), but they aren't shown as a bubble above the Hush chat list | PARTIAL. A UI-only follow-up for vibeloop2's Hush home (#85): show friends' newest text Mood above the chat list |
| 19 | Multi-device / linked devices + web client (WhatsApp) | Accounts sign in on several devices (`auth_sessions`, "Your devices", revoke). The app builds for web (Expo web). E2EE reads only on the newest device key (doc 19, T2) | PARTIAL. A true linked-device model and E2EE fan-out are in vlq #54 |
| 20 | Shopping tags on posts (Instagram) | Stash products exist (`/store/products`), but posts can't tag a product | MISSING. Small follow-up: `Post.product_id` + a tag chip on the card (needs a migration). Proposed as a new vlq task |
| 21 | Broadcast lists (WhatsApp: one message to many 1:1 chats) | Not built. Channels (#12) cover the one-to-many need without spamming 1:1 chats | Not planned (by design) |

## Follow-ups created

- Notes bubble above the Hush chat list (UI only): for vibeloop2 with the Hush home (#85).
- Shopping tags on posts: new vlq task (migration needed).
- Remix / Duet: part of Cutroom (#49).
