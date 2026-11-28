# Glow feature audit (EM-26-004)

This lists every Glow requirement in Enterprise Master section 13 (127 rows) and its status, taken from `docs/registers/ENTERPRISE_MASTER_TRACE.csv` as of 2026-11-28. Statuses are recorded in that trace, not set here: change the trace, then regenerate this page from it.

| Status | Rows |
|---|---:|
| EXISTING | 58 |
| PARTIAL | 43 |
| IN_PR | 15 |
| MISSING | 7 |
| NEEDS_DECISION | 3 |
| OWNER | 1 |

`IN_PR` means the code is written and waiting in the open PR named in the evidence column. `OWNER` and `NEEDS_DECISION` rows wait for the owner.

## MISSING (7)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-052 | Glow Pulse – Short Video Platform | Side-by-side collaboration. | Side-by-side (duet) recording + render |
| EM-13-054 | Glow Pulse – Short Video Platform | Video quality selection. | Rendition ladder + quality picker |
| EM-13-079 | Glow Live | Guest participation. | Guest participation in live |
| EM-13-080 | Glow Live | Live moderator roles. | Live moderator roles |
| EM-13-085 | Glow Live | Live replay. | Live replay (VOD) |
| EM-13-086 | Glow Live | Live analytics. | Live analytics |
| EM-13-087 | Glow Live | Emergency stream termination. | Admin emergency end-stream in Mission Control |

## PARTIAL (43)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-001 |  | Build GLOW as an original modern social content platform. | Umbrella rule; many sub-features partial/missing (live, remix, creator studio pieces) |
| EM-13-010 | Glow Feed | Collaborative posts. | Add collab invite/accept and dual-author display |
| EM-13-015 | Glow Feed | Nested replies. | Confirm threaded rendering of nested replies in mobile Social comments |
| EM-13-019 | Glow Feed | Post sharing. | Add share links (public_site post URL) + native share sheet |
| EM-13-023 | Glow Feed | Comment restrictions. | Add per-post comment controls (off/followers) |
| EM-13-024 | Glow Feed | Audience selection. | Add custom audience lists |
| EM-13-025 | Glow Feed | Hide like counts. | Server-side per-post hide counts + viewer setting |
| EM-13-030 | Glow Pulse – Short Video Platform | Swipe-based video navigation. | Verify full-screen vertical swipe pager |
| EM-13-031 | Glow Pulse – Short Video Platform | Video recording. | Confirm in-app video recording |
| EM-13-032 | Glow Pulse – Short Video Platform | Multi-clip recording. | Wire multi-clip render to server render worker |
| EM-13-034 | Glow Pulse – Short Video Platform | Video cropping. | Apply crop in video render pipeline |
| EM-13-037 | Glow Pulse – Short Video Platform | Text overlays. | Burn overlays via render worker |
| EM-13-039 | Glow Pulse – Short Video Platform | Stickers. | Stickers on Flicks video not rendered |
| EM-13-041 | Glow Pulse – Short Video Platform | Voiceover. | Record voiceover track and mix in render |
| EM-13-044 | Glow Pulse – Short Video Platform | Audio attribution. | Show 'Original audio · @user' attribution in Flick UI |
| EM-13-046 | Glow Pulse – Short Video Platform | Video covers. | Add cover frame picker |
| EM-13-047 | Glow Pulse – Short Video Platform | Video reactions. | Allow video Echo reactions |
| EM-13-049 | Glow Pulse – Short Video Platform | Video sharing. | Same as post sharing |
| EM-13-051 | Glow Pulse – Short Video Platform | Video remix. | Build video remix flow with allow-remix permission |
| EM-13-055 | Glow Pulse – Short Video Platform | Autoplay controls. | Add autoplay setting (wifi/always/never) |
| EM-13-056 | Glow Pulse – Short Video Platform | Data saver mode. | Glow data saver (low renditions, no autoplay) |
| EM-13-058 | Glow Pulse – Short Video Platform | Music and remix features must respect licensing and creator permissions. | Enforce sound licence + creator remix permission |
| EM-13-063 | Glow Moments – Stories | Story reactions. | Add quick emoji reactions on Blinks |
| EM-13-081 | Glow Live | Comment filters. | Apply filters to live comments |
| EM-13-082 | Glow Live | Live reporting. | Add live report target + fast queue |
| EM-13-083 | Glow Live | Scheduled live events. | Backend for scheduled lives |
| EM-13-084 | Glow Live | Live event reminders. | Push reminder at live start |
| EM-13-092 | Glow Explore | Trending videos. | Trending Flicks filter |
| EM-13-093 | Glow Explore | Local creators. | Local creators rail |
| EM-13-095 | Glow Explore | Category discovery. | Category browse in Drift |
| EM-13-099 | Glow Explore | Content preference filters. | Explore preference filters |
| EM-13-101 | Glow Explore | Provide transparent discovery controls and avoid manipulative engagement patterns. | Document anti-manipulation policy |
| EM-13-102 | Glow Creator Studio | Creator profile. | Creator profile type |
| EM-13-103 | Glow Creator Studio | Professional dashboard. | Consolidated professional dashboard |
| EM-13-106 | Glow Creator Studio | Impression analytics. | Impression tracking |
| EM-13-108 | Glow Creator Studio | Video watch time. | Expose watch time to creators |
| EM-13-114 | Glow Creator Studio | Content rights management. | Creator-facing rights management UI |
| EM-13-115 | Glow Creator Studio | Monetization eligibility. | Monetization eligibility criteria |
| EM-13-119 | Glow Communities | Interest-based communities. | Interest category on Hoods |
| EM-13-121 | Glow Communities | Community posts. | Richer community posts with media |
| EM-13-122 | Glow Communities | Community polls. | Community poll in Hood board |
| EM-13-123 | Glow Communities | Community events. | Hood events with RSVP |
| EM-13-127 | Glow Communities | Community reporting. | Hood report target + mod queue |

## IN_PR (15)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-008 | Glow Feed | Question posts. | in open PR #390; was MISSING (backend/app/main.py:413 — post kinds lack question; only Blink question stickers (routes_blink_stickers.py)) |
| EM-13-009 | Glow Feed | Link posts. | in open PR #390; was MISSING (backend/app/main.py:413 — no link kind / link preview for posts) |
| EM-13-022 | Glow Feed | Post archiving. | in open PR #305; was MISSING (backend/app/main.py:455 — delete only sets hidden; no archive/unarchive for posts (only Blink archive)) |
| EM-13-036 | Glow Pulse – Short Video Platform | Countdown timer. | in open PR #342; was MISSING (grep countdown — only Blink countdown stickers/Event Countdowns add-on; no camera timer) |
| EM-13-053 | Glow Pulse – Short Video Platform | Video reply to comments. | in open PR #359; was MISSING (backend/app/main.py:474 — comments accept text/photo/moji only) |
| EM-13-062 | Glow Moments – Stories | Audio stories. | in open PR #356; was MISSING (backend/app/routes_media.py:150 — no audio Blink handling) |
| EM-13-065 | Glow Moments – Stories | Story mentions. | in open PR #323; was MISSING (grep mention in routes_media spark — no Blink mention tagging/notify) |
| EM-13-072 | Glow Moments – Stories | Custom story audience. | in open PR #366; was MISSING (backend/app/routes_media.py:136 — only close bool; no custom list/hide-from for Blinks (Moods have moodCircle)) |
| EM-13-077 | Glow Live | Live comments. | in open PR #284; was MISSING (mobile/src/screens/LiveLane.tsx — no live comments backend) |
| EM-13-078 | Glow Live | Live reactions. | in open PR #284; was MISSING (mobile/src/screens/LiveLane.tsx — hearts described only in copy) |
| EM-13-098 | Glow Explore | Safe search. | in open PR #392; was MISSING (grep safeSearch/sensitive — none) |
| EM-13-105 | Glow Creator Studio | Reach analytics. | in open PR #351; was MISSING (backend/app/routes_insights.py:22 — views only, no unique reach) |
| EM-13-111 | Glow Creator Studio | Collaboration requests. | in open PR #344; was MISSING (grep collab.?request — none; collab field only) |
| EM-13-112 | Glow Creator Studio | Brand enquiry forms. | in open PR #385; was MISSING (grep brand enquir — none (brands.py is admin brands)) |
| EM-13-120 | Glow Communities | Regional communities. | in open PR #391; was MISSING (backend/app/models.py:361 — Town has no region field) |

## NEEDS_DECISION (3)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-042 | Glow Pulse – Short Video Platform | Licensed music library. | backend/app/routes_sounds.py:80 — catalogue + admin/src/pages/Sounds.tsx, RightsRegistry; licensed library needs paid provider |
| EM-13-076 | Glow Live | Live video broadcasting. | mobile/src/screens/LiveLane.tsx:28 — 'Live broadcasting' NotReady, needs streaming servers |
| EM-13-107 | Glow Creator Studio | Audience analytics. | mobile/src/screens/Extras.tsx:75 — 'Audience map' NotReady |

## OWNER (1)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-113 | Glow Creator Studio | Creator verification. | grep verified — no creator verification; KycDesk is payouts KYC |

## EXISTING (58)

| id | sub-area | requirement | evidence / gap |
|---|---|---|---|
| EM-13-002 | Glow Feed | Photo posts. | backend/app/main.py:413 — kind photo accepted; media upload validated |
| EM-13-003 | Glow Feed | Video posts. | backend/app/main.py:413 — kind motion + edit trim/speed; render.enqueue video render |
| EM-13-004 | Glow Feed | Text posts. | backend/app/main.py:413 — kind thought (text post with bg) |
| EM-13-005 | Glow Feed | Carousel posts. | backend/app/main.py:422 — media list >1 → carousel |
| EM-13-006 | Glow Feed | Audio posts. | backend/app/main.py:414 — audio posts require uploaded audio via routes_sounds.check_audio_post |
| EM-13-007 | Glow Feed | Poll posts. | backend/app/main.py:405 PostPoll; routes_micro.py:34 vote |
| EM-13-011 | Glow Feed | Scheduled posts. | backend/app/routes_schedule.py:92 — list/reschedule/publish-now; admin App.tsx:508 |
| EM-13-012 | Glow Feed | Draft posts. | backend/app/routes_drafts.py:69 — GET/PUT/DELETE drafts; mobile/src/screens/Drafts.tsx |
| EM-13-013 | Glow Feed | Likes and reactions. | backend/app/main.py:462 — reaction toggle with notify |
| EM-13-014 | Glow Feed | Comments. | backend/app/main.py:474; routes_feed.py:100 |
| EM-13-016 | Glow Feed | Mentions. | backend/app/main.py:436 — social_notify.mentions on post; comment notifies @mentions |
| EM-13-017 | Glow Feed | Hashtags. | backend/app/main.py:425 — tags stored when defaults.glow.hashtags on; Discover trending tags |
| EM-13-018 | Glow Feed | Location tags. | backend/app/routes_places.py:57 — place search/reverse; PostIn place |
| EM-13-020 | Glow Feed | Post bookmarking. | backend/app/main.py:514 save edge; routes_micro.py:66 collections; mobile/src/screens/Keepers.tsx |
| EM-13-021 | Glow Feed | Post editing. | backend/app/routes_posts_edit.py:30 — post edit |
| EM-13-026 | Glow Feed | Following-only feed. | backend/app/routes_feed.py:57 — circle mode = follows+friends |
| EM-13-027 | Glow Feed | Latest-first feed. | backend/app/routes_feed.py:79 — default branch orders by at desc |
| EM-13-028 | Glow Feed | Content preference controls. | backend/app/routes_social2.py:210 feed-dial; routes_ranking.py:119 not-interested |
| EM-13-029 | Glow Pulse – Short Video Platform | Vertical short videos. | mobile/src/lib/lexicon.ts — Flicks=reels; backend/app/main.py:413 motion kind; mobile/src/components/VideoClip.tsx |
| EM-13-033 | Glow Pulse – Short Video Platform | Video trimming. | backend/app/main.py:403 — trim validation; render.enqueue real trim |
| EM-13-035 | Glow Pulse – Short Video Platform | Playback speed. | backend/app/main.py:403 — speed in edit; render applies speed |
| EM-13-038 | Glow Pulse – Short Video Platform | Captions. | backend/app/captions.py:70 — auto/manual captions |
| EM-13-040 | Glow Pulse – Short Video Platform | Filters. | backend/app/main.py:416 — lens validated against defaults.glow.lenses; AR lenses NotReady Studio.tsx:242 |
| EM-13-043 | Glow Pulse – Short Video Platform | Original audio. | backend/app/routes_sounds.py:151 — user uploads original sound; link_post_sound |
| EM-13-045 | Glow Pulse – Short Video Platform | Video drafts. | backend/app/routes_drafts.py:75 — drafts store any kind incl. video |
| EM-13-048 | Glow Pulse – Short Video Platform | Video comments. | backend/app/main.py:474 — same comment API for Flicks |
| EM-13-050 | Glow Pulse – Short Video Platform | Video bookmarking. | backend/app/main.py:514 — save works for any post incl. Flicks |
| EM-13-057 | Glow Pulse – Short Video Platform | Creator analytics. | backend/app/routes_insights.py:22 — per-post views/reactions/comments/shares/saves, followers |
| EM-13-059 | Glow Moments – Stories | Photo stories. | backend/app/routes_media.py:139 — POST /sparks with image media |
| EM-13-060 | Glow Moments – Stories | Video stories. | backend/app/routes_media.py:150 — blinkVideoMaxSec check |
| EM-13-061 | Glow Moments – Stories | Text stories. | backend/app/routes_media.py:136 — text required, hue bg |
| EM-13-064 | Glow Moments – Stories | Story replies. | backend/app/routes_v6.py:85 — reply to Blink into chat |
| EM-13-066 | Glow Moments – Stories | Story polls. | backend/app/main.py:559 — Blink poll vote; routes_blink_stickers.py quiz/slider |
| EM-13-067 | Glow Moments – Stories | Question stickers. | admin/src/App.tsx:2134 — STICKER_KINDS question; routes_blink_stickers.py:118 answer |
| EM-13-068 | Glow Moments – Stories | Countdown stickers. | admin/src/App.tsx:2139 — countdown sticker |
| EM-13-069 | Glow Moments – Stories | Link stickers. | admin/src/App.tsx:2138 — link sticker |
| EM-13-070 | Glow Moments – Stories | Story highlights. | backend/app/routes_highlights.py:72 — CRUD + /users/{uid}/highlights |
| EM-13-071 | Glow Moments – Stories | Close-friends stories. | backend/app/models.py:199 — Spark.close; routes_media.py:137 close flag |
| EM-13-073 | Glow Moments – Stories | Story archive. | backend/app/routes_highlights.py:37 — Blink archive |
| EM-13-074 | Glow Moments – Stories | Story viewer list. | backend/app/routes_v6.py:72 — viewer list |
| EM-13-075 | Glow Moments – Stories | Configurable expiry. | backend/app/routes_media.py:144 — story timer choices capped by limits.blinkHours |
| EM-13-088 | Glow Explore | User discovery. | backend/app/routes_search2.py:145 — typo-tolerant people search; mobile/src/screens/Discover.tsx |
| EM-13-089 | Glow Explore | Content discovery. | mobile/src/screens/Discover.tsx:2 — discovery grid of Drops & Flicks |
| EM-13-090 | Glow Explore | Trending hashtags. | backend/app/regional_trends.py:65 — trending tags; Discover.tsx:21 |
| EM-13-091 | Glow Explore | Trending audio. | backend/app/routes_sounds.py:101 |
| EM-13-094 | Glow Explore | Regional content. | backend/app/regional_trends.py:65 — regional trends; admin RegionalTrends.tsx |
| EM-13-096 | Glow Explore | Search history. | backend/app/routes_search2.py:183 |
| EM-13-097 | Glow Explore | Search suggestions. | backend/app/routes_search2.py:167 |
| EM-13-100 | Glow Explore | Not-interested controls. | backend/app/routes_ranking.py:119 — with list/undo |
| EM-13-104 | Glow Creator Studio | Content performance. | backend/app/routes_insights.py:22 — per-post performance |
| EM-13-109 | Glow Creator Studio | Engagement reports. | backend/app/routes_insights.py:41 — engagement report |
| EM-13-110 | Glow Creator Studio | Scheduled publishing. | backend/app/routes_schedule.py:92 — scheduled publishing |
| EM-13-116 | Glow Creator Studio | Revenue reports where applicable. | backend/app/routes_insights.py:45 — earnings in analytics; mobile/src/screens/Earn.tsx |
| EM-13-117 | Glow Communities | Public groups. | backend/app/models.py:361 Town.open; routes_chat.py:595 /towns |
| EM-13-118 | Glow Communities | Private groups. | backend/app/routes_chat.py:683 — invite codes; approval flag |
| EM-13-124 | Glow Communities | Membership requests. | backend/app/routes_social2.py:263 — approve/deny join requests |
| EM-13-125 | Glow Communities | Moderator controls. | backend/app/routes_social2.py:107 — kick/ban; routes_chat.py:695 roles |
| EM-13-126 | Glow Communities | Community guidelines. | backend/app/models.py:369 — house rules accepted on joining |
