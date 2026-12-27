"""Server-driven app config: layered deep-merge (base → country → zone → slab → lang) + validation.
Layers live in kv ns "config" (key = layerKey); version in kv ("config_meta","version"); zones/slabs/languages in kv ns "appcfg"."""
import copy, marshal, re, json, hashlib, threading
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import button_rules as _buttons  # admin control of single buttons
from . import sections_cfg as _sections  # admin control of collapsible sections

# Our own Gen-Z names (server-driven). Screen keys never change — only labels/strings.
EN_STRINGS = {"module.social": "Glow", "module.chat": "Hush", "module.Social": "Glow", "module.Chat": "Hush",
              "nav.Home": "Hub", "nav.Explore": "Drift", "nav.Create": "Make", "nav.Motion": "Flicks", "nav.Profile": "Me",
              "nav.Chats": "Hush", "nav.Friends": "Squad", "nav.Vibes": "Moods", "nav.Towns": "Hoods", "nav.ChatMe": "Me",
              "name.story": "Blinks", "name.post": "Drops", "name.store": "Kiosk", "name.subscription": "Backstage Pass", "name.tip": "Props",
              "name.payout": "Cashout", "name.ads": "Boosts"}
# Screens that are still demos (no real backend yet): hidden for users until switched on in admin (Screen Switches).
DEMO_ONLY_SCREENS = ["Editor", "Copilot", "Live"]
MONEY_FLAGS = ["money", "subscriptions", "store", "tips", "ads", "platformFees", "adAutoTopup"]
NAV = lambda items: [{"key": k, "label": l, "icon": i, "enabled": True, "order": n + 1} for n, (k, l, i) in enumerate(items)]
# V2 §0.2 nav (vlq #350): GLOW Today/Explore/Create/Spaces/Me, HUSH Inbox/Rooms/Work/Vault/Me. Off until features.navV2.
# Keys are new tab names; the app maps each to a screen and maps old tab deep links (Home→Today, Chats→Inbox, …).
NAV_V2 = {"social": NAV([("Today", "Today", "home"), ("Explore", "Explore", "compass"), ("Create", "Create", "plus"), ("Spaces", "Nooks", "town"), ("Me", "Me", "user")]),
          "chat": NAV([("Inbox", "Inbox", "message"), ("Rooms", "Rooms", "town"), ("Work", "Work", "users"), ("VaultTab", "Vault", "sparkle"), ("HushMe", "Me", "user")])}
NAV_V2_ALIAS = {"Home": "Today", "Profile": "Me", "Motion": "Explore", "Chats": "Inbox", "Towns": "Rooms", "Friends": "Inbox", "Vibes": "Inbox", "ChatMe": "HushMe"}
MENU_LISTS = ("top", "drawer", "quick", "profile", "settings")
MENU_ACTIONS = ("openHush", "openGlow")  # app actions that aren't a screen (switch module)
ROUTE_RE = re.compile(r"^[A-Z][A-Za-z0-9]{1,39}$")
MI = lambda items: [{"key": k, "label": l, "icon": i, "route": r, "enabled": True, "order": n + 1} for n, (k, l, i, r) in enumerate(items)]  # noqa: E731
# EM-05: every menu beyond the bottom tabs is server-driven. Defaults mirror today's screens, so nothing changes until
# an admin edits them. Items open an in-app route (RouteGuard falls back to Home if a route is unknown) or an https
# link on an allowed domain. module: social|chat|both.
BASE_MENUS = {
    "top": MI([("search", "Search", "search", "Search"), ("notifications", "Alerts", "bell", "Notifications")]),
    "drawer": [],
    "quick": MI([("post", "New post", "plus", "NewPost"), ("story", "Story", "camera", "NewPost"), ("live", "Go live", "radio", "Live")]),
    # profile + settings mirror the app's Me menu (screens/Money.tsx) and Control Room (screens/Extras.tsx SettingsHub)
    # exactly, so switching those screens to config loses nothing. Per-item feature/screen switches still apply in the app.
    "profile": MI([("cashflow", "Cash Flow", "cash", "CashFlow"), ("studio", "Creator Studio", "wand", "CreatorHub"), ("insights", "Insights", "chart", "Growth")])
               + [{"key": "hush", "label": "Open Hush", "icon": "chat", "action": "openHush", "enabled": True, "order": 4}]
               + [{**x, "order": x["order"] + 4} for x in MI([("scheduled", "Scheduled", "clock", "Scheduled"), ("saved", "Saved", "bookmark", "SaveStack"),
                   ("keepers", "Keepers", "bookmark", "Vault"), ("knocks", "Follow Knocks", "users", "FollowRequests"), ("lens", "Live Lens", "camera", "LiveCamera"),
                   ("love", "Love Trail", "heart", "LoveTrail"), ("mood", "Mood Drop", "smile", "MoodDrop"), ("privacy", "Privacy & Safety", "shield", "Trust"),
                   ("learn", "Level Up", "book", "Learn"), ("whatsin", "What's In", "star", "Features"), ("help", "Help & Support", "bulb", "ContentHub"),
                   ("settings", "Control Room", "gear", "SettingsHub")])],
    "settings": MI([("help", "Help & Support", "bulb", "ContentHub"), ("speakup", "Speak Up", "flag", "SpeakUp"), ("extras", "Glow Extras", "spark", "GlowExtras"),
                    ("outbox", "Outbox", "send", "Outbox"), ("accounts", "Five Faces", "users", "Accounts"), ("region", "Region & Lingo", "globe", "LanguageRegion"),
                    ("privacy", "Privacy & Safety", "shield", "Trust"), ("emoji", "VibeMoji & Reaction Pack", "smile", "Emoji"),
                    ("dashboard", "Privacy dashboard", "eye", "PrivacyDashboard"), ("wellbeing", "Wellbeing", "clock", "Wellbeing"),
                    ("insights", "Creator insights", "chart", "CreatorInsights"), ("archive", "Blink archive & glints", "archive", "BlinkArchive"),
                    ("copyright", "Copyright", "flag", "Copyright"), ("boosts", "My Boosts", "bolt", "Boosts"), ("ads", "Ads Manager", "chart", "Business"),
                    ("feedprefs", "Stream preferences", "spark", "FeedPrefs"), ("adprefs", "Ad preferences", "shop", "AdPreferences"),
                    ("about", "About LoopVib", "loops", "HushAbout")]),
    "floating": {"enabled": False, "label": "Create", "icon": "plus", "route": "CreateHub"},
    "allowedDomains": [],
}
BASE_MENUS["back"] = {"home": "confirm", "hush": "glow"}  # EM-05-016: ask before leaving; Hush home → back to Glow first
BASE = {
    "motion": __import__('app.motion_cfg', fromlist=['DEFAULT']).DEFAULT,
    "menus": BASE_MENUS,
    "buttons": {},  # admin: {screen or "*": {English words: false}}; see button_rules (must-have ones never off)
    "sections": {},  # admin: {screen: {sectionId: {shown, open}}}; see sections_cfg (safety sections never hidden)
    "modules": {"social": True, "chat": True},
    "nav": {"social": NAV([("Home", "Hub", "home"), ("Explore", "Drift", "compass"), ("Create", "Make", "plus"), ("Motion", "Flicks", "play"), ("Profile", "Me", "user")]),
            "chat": NAV([("Chats", "Hush", "message"), ("Friends", "Squad", "users"), ("Vibes", "Moods", "sparkle"), ("Towns", "Hoods", "town"), ("ChatMe", "Me", "user")])},
    # V2 §0.2 tab sets (vlq #350) live in the same Nav Builder lists, switched by features.navV2 (OFF). Labels/order/icons stay editable.
    "screens": {k: True for k in ["Live", "Payout", "Copilot", "Earnings", "ReleaseGate", "LoopDetail", "Towns", "Vibes", "ChatThread", "Friends", "Security", "Settings",
                                    "CreatorHub", "CreateHub", "Vault", "Loops", "NewLoop", "FanReact", "Archive", "Editor", "Audio", "Library", "Memory", "Features", "Learn", "IconKit"]} | {k: False for k in DEMO_ONLY_SCREENS},
    "navV2": {"social": [], "chat": []},
    "features": {k: True for k in ["dswitch", "swipeWorlds", "chatBubble", "post2chat", "draftBridge", "focusSwitch", "statuses", "towns", "viewOnce", "sendLater",
                                   "polls", "fadeChat", "chatLock", "payouts", "paidLoops", "live", "promos",
                                   "blog", "news", "appLinks", "reviews", "productReviews", "vouches", "speakUp",
                                   "realtime", "readReceipts", "typing", "voiceNotes", "calls", "push", "e2ee", "snaps", "storyViewers", "followRequests", "liveCamera", "chatMedia", "moodMedia", "hushSettings"]} | {k: False for k in MONEY_FLAGS} | {"demoMode": False, "mediaDownloads": False, "library": False, "showNotReady": False, "timeBox": False, "discoveryReset": False, "moodDiscovery": False, "focusViewing": False, "communityQuestions": False, "creatorRequests": False, "loopTrails": False, "skillJourney": False, "loopPulse": False, "momentCards": False, "dailyDigest": False, "communityPremiere": False, "feedDial": True, "moodRing": True, "echoes": True, "hiddenVault": True, "blinkChains": True, "canvasPosts": True, "watchParty": True, "personas": True, "videoRender": True, "callsV2": True, "moodCircle": True, "richReplies": True, "hoodWatch": True, "darkroom": True, "duets": False} | {k: True for k in ["searchV2", "highlights", "blinkStickers", "wellbeing", "copyrightFlow", "commentsV2", "notInterested", "watchEvents", "drafts", "audioPosts", "sounds", "places"]} | {"orbit": False, "groupCalls": True},  # orbit: off until privacy/safety sign-off  # showNotReady: testers see "not ready yet" notices
    # v3 money: everything off until the admin turns it on (Money settings mirrors into the base layer)

    "limits": {"maxAccounts": 5, "maxGroupSize": 50, "statusHours": 24, "editWindowMin": 15, "undoWindowMin": 60, "soundMaxSec": 300, "noticeGroupWindowMin": 360, "nearbyMaxKm": 25, "orbitTtl1Min": 15, "orbitTtl2Min": 60, "orbitTtl3Min": 480, "orbitMaxViewers": 20, "groupCallMax": 4, "postExpiryMinMin": 10, "postExpiryMaxDays": 365, "glowDiscoveryDays": 14, "glowLookDays": 30, "glowChainMax": 50, "circleMax": 150, "searchHistoryMax": 30, "searchHistoryKeepDays": 90},  # + user_app.SETTINGS (merged below)
    "fees": {"platformFee": 0.0},  # §13: off until approved
    "languages": {"default": "en", "available": ["en"], "strings": EN_STRINGS},   # R100: English only for the first release; the other codes are in ALL_LANGS for admins
    "banner": None,
    "moduleNames": {"social": "Glow", "chat": "Hush"},
    "rtc": {"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},  # v6: public STUN only; TURN creds via GET /rtc/ice
}
BASE["features"]["settingsSearch"] = True  # settings search in Glow and Hush (owner, 30 Nov); each person can also hide it (settings.showSettingsSearch)
BASE["features"]["onboardingV2"] = True  # Onboarding v2 (own line so it never collides with the shared flags line)
BASE["features"]["liveReactionCounts"] = False  # L1606: the author's live reaction counter (live_counts.after_react)
BASE["features"]["deviceRateLimit"] = False  # L64: writes also counted per phone (x-device-id), 3 accounts' worth (ratelimit.enforce_write)
BASE["features"]["rtlLayout"] = False  # mirror the layout for ur/ks/sd (vibeloop2) — opt-in until every screen is checked RTL
BASE["features"].setdefault("passwordChange", False)  # change or reset a password (routes_password.py)
BASE["features"].setdefault("audioSlides", False)  # M3 a sound among the photos and videos of a post (routes_schedule.check_media_list); older apps can't show it
BASE["features"].setdefault("signupId", False)  # R193: a new account opens after one ID proof is accepted (signup_id.py); OFF until the owner and a lawyer say
BASE["features"].setdefault("recovery", False)  # L1776: restore last tab, safe mode after 3 failed starts, app details on support tickets (mobile/src/lib/recovery.ts)
BASE["features"].setdefault("adultBlock", False)  # R193 (c): posts marked 18+ are never shown to anyone not known to be 18+ (adult_posts.py)
BASE["features"].setdefault("sectionAge", False)  # R193: an admin age for Glow, Hush, Blink and Drift (section_age.py)
BASE["features"].setdefault("teenSignup", False)  # R193: 16-17 may sign up, only while guardian consent (safety.parentalConsent) is on too
BASE["features"].setdefault("blinkShots", False)  # B5 the author is told about a screenshot of a Blink (routes_v6.py); the app has to report it
BASE["features"].setdefault("relatedPosts", False)  # G17 "more like this" under a post (related_posts.py)
BASE["features"].setdefault("safetySignals", False)  # flags for staff: adults writing first to many under-18s, waves of reports (safety_signals.py)
BASE["features"].setdefault("contactMatch", False)  # O3 find people by phone number, both sides opted in (contact_match.py)
BASE["features"].setdefault("callHold", False)  # put a one-to-one call on hold (calls.py call.state)
BASE["features"].setdefault("commentRules", False)   # who can mention me, slow mode on my Drops (comment_rules.py)
BASE["features"].setdefault("colourSearch", False)   # G16: find posts by colour (colour_search.py)
BASE["features"].setdefault("moodSearch", False)  # G16: posts by mood on the search page
BASE["features"].setdefault("messaging", True); BASE["features"].setdefault("discovery", True)      # R185 area masters (ON, released)
BASE["features"].setdefault("passkeys", False)  # A11 sign in with a passkey (passkeys.py); also needs PASSKEY_RP_ID and PASSKEY_ORIGINS
BASE["features"].setdefault("imageAlt", True)  # ON: the released app has it. M23: people's own descriptions of their pictures, for screen readers
for _k in ("mysteryDrop", "togetherTimer", "placeDrop"): BASE["features"].setdefault(_k, True)   # ON: the released app has these chat cards; L1792 (vibeloop5 bg): the admin's switches now close them
BASE["features"].setdefault("editHistory", True)  # ON: the released app has it. P18: earlier texts of an edited Hush message are kept (5) and shown to its readers
BASE["features"].setdefault("safetyNumbers", False)  # R162: compare a code with the other person (E2EE chats), a warning when it changes
BASE["features"].setdefault("chatSafety", False)  # P11: block, report or leave from a Hush chat's own panel
BASE["features"].setdefault("forwardLabel", True)  # ON: the released app has it. P02: "Forwarded" on a passed-on Hush message (a count, never from whom)
BASE["features"].setdefault("tonePreview", False)  # R72 (tab vibeloop6): hear the tones the app ships, in Hush notifications; which ones: defaults.hush.tones
BASE["features"].setdefault("chatMultiSelect", False)  # R72 (tab vibeloop6): pick several Hush chats and archive, mute or mark them read at once
BASE["features"].setdefault("contactLookOneWay", False)  # owner 13 Dec (vibeloop3): ON = a person may look up numbers without being findable themselves; being found stays each person's own tap (contact_match.py)
BASE["features"].setdefault("glowMessages", False)  # owner 13 Dec (vibeloop3): Glow's own inbox; chats started on Glow show there and not in Hush. OFF = Hush lists every chat
BASE["features"].setdefault("mentionJump", False)  # R72 (tab vibeloop6): a button that jumps to a message naming me in a Hush chat
BASE["features"].setdefault("photoShrink", False)  # 14 Dec, starts OFF like every new switch; ON = Android reads a picked photo at the size it is sent (modules/vl-photo); OFF = the old picker, which opens the whole photo in memory
BASE["features"].setdefault("videoShrink", False)  # 20 Dec M09, starts OFF; ON = Android makes a big picked video smaller before sending (modules/vl-video, androidx media3, final build)
BASE["features"].setdefault("uploadQualityEach", False)  # 15 Dec, OFF: the phone asks 720p, HD or Original before each pick for people who turned on "Ask each time" (lib/uploadQuality)
BASE["features"].setdefault("chatMultiSend", False)  # L1203/L1204/L1208: several files of mixed types in one Hush send (POST /conv/{cid}/messages/batch), "Original quality" photos; up to limits.chatMultiSendMax
BASE["features"].setdefault("multiIdentity", False)  # L1179: one account, personal and creator Glow profile presentations (/me/identity); creator needs a professional account mode; limits.creatorLinksMax
BASE["features"].setdefault("townBoard", False)  # L1025/L1329 Tribe Board: pinned announcements, edit, optional members' comments (/towns/{tid}/board/posts); limits.townBoardPosts
BASE["features"].setdefault("townPolls", False)  # L1330 Tribe Polls: polls inside a Hood, one vote per member, close time (/towns/{tid}/polls)
BASE["features"].setdefault("townMedia", False)  # L120 Town detail: cover picture by owner/admins and a media tab (/towns/{tid}/cover, /towns/{tid}/media)
BASE["features"].setdefault("townFiles", False)  # L1246 Town file library: members share files, open by signed link (/towns/{tid}/files); limits.townFileMaxMb
BASE["features"].setdefault("languagePulse", False)  # L1151 Language Pulse: public posts by language (/discover/by-language); posts.lang set at create
BASE["features"].setdefault("nammaVoice", False)  # L992 Namma Voice: public audio Drops tagged with an Indian language, a shelf by language (/namma-voice); needs audioPosts; limits.nammaVoiceMaxSec
BASE["features"].setdefault("campusBuzz", False)  # L997 Campus Buzz: college Towns (kind "campus"), joined by a college e-mail code or a request; adults only (/campus, /admin/campus/colleges)
BASE["features"].setdefault("matchVibes", False)  # L998 Match Vibes: a fan room per match, open 60 min before to 6 h after; sides, reactions, chat; NO betting (/matches, /admin/match-vibes)
BASE["features"].setdefault("hookTemplates", False)  # L1101 Hook 3: admin-managed 3-second opening hooks for Flicks (/studio/hooks, /admin/hooks); Glow only
BASE["features"].setdefault("snapScore", False)  # R164 (tab vibeloop6): Zaps sent and received; adults only; hidden unless the person picks who sees it
BASE["features"].setdefault("friendMap", False)  # R164 (tab vibeloop6): Orbit's people around me by direction and distance; my position stays on the phone
BASE["features"].setdefault("stitch", False)  # R164 (tab vibeloop6): the first seconds of someone's video, then yours; only where they allow duets
BASE["features"].setdefault("spotlight", False)  # R164 (tab vibeloop6): the most-watched short videos, never paid for
BASE["features"].setdefault("vibeId", False)  # R167-01 VibeID (tab vibeloop7): one Glow identity card; seals from trust.py (vibe_id.py)
BASE["features"].setdefault("vibeConstellation", False)  # R167-04 (tab vibeloop7): interests <-> people graph (vibe_constellation.py)
BASE["features"].setdefault("vibeTrace", False)  # R167-07 (tab vibeloop7): own private timeline (vibe_trace.py)
BASE["features"].setdefault("roundVideo", False)  # round video messages in chats (owner 16 Dec, vibeloop5)
BASE["features"].setdefault("vibeCapsulePlace", False)  # R167-08 (tab vibeloop7): a capsule to oneself that opens at a place; adults, location_gate, no position on the server
BASE["features"].setdefault("vibeCapsule", False)  # R167-08 (tab vibeloop7): Glow part: capsules to oneself and on a Drop; the chat part is chat_due (tab vibeloop2)
BASE["features"].setdefault("vibeEcho", False)  # R167-09 (tab vibeloop7): Echoes that answer Echoes (vibe_echo.py)
BASE["features"].setdefault("vibeArchive", False)  # R167-10 (tab vibeloop7): collections, saved and archived Drops together (vibe_archive.py)
BASE["features"].setdefault("vibeFlow", False)  # R167-15 (tab vibeloop7): a discovery journey by interest (vibe_flow.py)
BASE["features"].setdefault("vibeStage", False)  # R167-16 (vibeloop3): a staged live with scenes, votes and viewers' choices (vibe_stage.py)
BASE["features"].setdefault("avatarMaker", False)  # R164 (tab vibeloop6): a drawn avatar made from parts, drawn on our server
BASE["features"].setdefault("avatarPeople", False)  # LoopVib15: ready 3D people in the avatar maker; which ones: defaults.avatar.people
BASE["features"].setdefault("tonePreview", False)  # R72 (tab vibeloop6): hear the tones the app ships, in Hush notifications; which ones: defaults.hush.tones
BASE["features"].setdefault("chatMultiSelect", False)  # R72 (tab vibeloop6): pick several Hush chats and archive, mute or mark them read at once
BASE["features"].setdefault("mentionJump", False)  # R72 (tab vibeloop6): a button that jumps to a message naming me in a Hush chat
BASE["features"].setdefault("quietKeyboard", False)  # H14: no keyboard suggestions in vault chats
BASE["features"].setdefault("moodSearch", False)  # G16: posts by mood on the search page
BASE["features"].setdefault("vaultTap", False)  # H13: three taps on an empty spot hide the open vault
BASE["features"].update({"moodGlow": False, "moodCity": False})  # Moods in Glow; the profile city on Moods (moods.py). Each person must also turn it on
BASE["features"].setdefault("resumeScreen", False)  # audit 005: after the phone closed the app, it opens the creating or settings screen again
BASE["features"].setdefault("callScreenShare", False)  # H19: share the screen in a 1:1 video call (browser)
BASE["features"].setdefault("moodPick", False)  # M16: a look picked from the mood, the hour and the tapped weather
BASE["features"].setdefault("silentMessages", False)  # audit-A H8: silent send (no notice, no push), per section
BASE["features"].setdefault("languagePacks", False)  # R100: other languages only after a native-speaker review (admin turns it on)
BASE["features"]["chatBubble"] = False  # V7-NAV: one way into Hush (the Glow⇄Hush switch); admins can turn the floating bubble back on
BASE["features"]["groupMediaLinks"] = False  # R23 (c): group files open only for current members, by a 5-minute member link (vibeloop2); OFF until proven on devices
BASE["features"]["tabEditor"] = False  # audit 5C: people reorder / hide optional Glow tabs (vibeloop4); OFF until the admin turns it on
BASE["features"].setdefault("membersPosts", False)  # R105: members-only posts (with Earn memberships and the creator's own tiers)
BASE["features"]["languagePacks"] = False  # R100 (owner, 2 Dec): English only until a native reviewer signs off each language; ON = the 18 packs apply
BASE["features"]["skyline"] = True  # R190: the Skyline design, ON (owner 12 Dec); a person or group can still be switched back via access grants
BASE["features"]["amoledTheme"] = False  # R90: the Black (AMOLED) appearance choice (vibeloop4), OFF until the admin turns it on
for _k in ("quizTimer", "wanderVisited", "loopStagePill", "hubTabs", "motionPreview", "settingsReset", "permissionExplain", "saathiSources", "saathiSuggest", "speakUpVoice", "fanTally", "musicSticker", "wordCards"): BASE["features"][_k] = False   # R72 slice 4 parts (tab vibeloop4), OFF until the admin turns them on
for _k in ("viewerSwipeDown", "searchJump", "draftLabel"): BASE["features"][_k] = False   # R72 slice 1 parts (tab vibeloop4), OFF
BASE["features"]["emojiSections"] = False  # R90: section chips in the reaction picker (vibeloop4), OFF until the admin turns it on
BASE["features"]["unreadBrief"] = False  # curated 082: unread catch-up in Hush (on the phone only), OFF until the admin turns it on
BASE["features"]["actionInbox"] = False  # curated 090: messages that ask you for something, across Hush chats (on the phone only), OFF until the admin turns it on
BASE["features"]["focusRing"] = False  # curated 045: a clear ring on the item the keyboard is on (web app), OFF until the admin turns it on
BASE["features"]["plainMode"] = False  # curated 048: plain mode in the accessibility settings (app only), OFF until the admin turns it on
BASE["features"]["fontChoice"] = False  # owner: a person chooses the font of the app (fonts of the phone itself, app only), OFF until the admin turns it on
BASE["features"]["videoControls"] = False  # owner media spec 3: start again and volume on a full-screen video (app only), OFF until the admin turns it on
BASE["features"]["ghostSchedule"] = False  # owner (row 643): a person chooses hours in which they are shown as offline, OFF until the admin turns it on
BASE["features"]["callFilters"] = False  # owner (row 670): the call list by missed, incoming and outgoing, and older calls; OFF until the admin turns it on
BASE["features"]["groupCallLog"] = False  # vibeloop6: group calls in the call list (GET /calls/group/mine)
BASE["features"]["homeDistrict"] = False  # choosing one's own district in the profile; OFF until the admin turns it on
BASE["features"]["watchHistory"] = False  # the Drops one watched, beside the saved ones; OFF until the admin turns it on
BASE["features"]["notifTypes"] = False  # choosing single notifications in the app; OFF until the admin turns it on
BASE["features"]["adStoryPages"] = False  # a story ad may have up to five pages (adPages.ts); one page while OFF
BASE["features"]["adCards"] = False  # a carousel ad shows all its cards, an event ad its time and place; OFF until the admin turns it on
for _k in ("adEnquiries", "adArea"): BASE["features"].setdefault(_k, False)   # R153: in the app, a campaign that asks for messages or a form, and the choice of where it runs
BASE["features"]["adLeadForm"] = False  # a lead-form ad opens its short form inside the app, OFF until the admin turns it on
BASE["features"]["hapticControls"] = False  # curated 049: vibration on taps, off/light/strong (Android), OFF until the admin turns it on
BASE["features"]["importantDigest"] = False  # curated 034: daily reminder about unread Hush messages that may need an answer (on the phone only), OFF until the admin turns it on
BASE["features"]["savedHub"] = False  # curated 009: starred Hush messages beside saved posts in Saved, OFF until the admin turns it on
BASE["features"]["prefsBackup"] = False  # curated 020: a passphrase-locked file of the person's app settings, kept by them (app only), OFF until the admin turns it on
BASE["features"]["phonePermissions"] = False  # 27 Dec (vibeloop4b): one page of the phone's permissions with why and the way to the phone's settings; app only, OFF
BASE["features"]["smartFolders"] = False  # audit-A H11: automatic Unread/Muted chat folders (vibeloop7), OFF until the admin turns it on
BASE["features"]["smartReplyChoice"] = False  # curated 089: the person's own "Suggested replies" off switch in Hush settings, OFF until the admin turns it on
BASE["features"]["hushCatchUp"] = True  # the Hush catch-up screen (released): its own admin switch (vibeloop7 admin sweep, vibeloop2)
BASE["features"]["langDrafts"] = False  # R84: serve the packs' machine-drafted app strings (reviewed=false) — OFF until a native speaker reviews them (vibeloop2)
BASE["features"]["catchUp"] = False  # audit-A G9: "You are all caught up" line in the Circle feed (vibeloop7), OFF until the admin turns it on
BASE["features"]["tagMemory"] = False  # L1633: the make screen offers the hashtags this person used before (kept on the phone only), OFF
BASE["features"]["publishBiometric"] = False  # L1558: releasing a Loop asks for this phone's fingerprint, face or screen lock first (as a cash-out does), OFF
BASE["features"]["commentThreads"] = False  # R95: collapsible comment threads (vibeloop7), OFF until the admin turns it on
BASE["features"]["mentionSuggest"] = False  # R95: @mention suggestions in the comment box (vibeloop7), OFF until the admin turns it on
BASE["features"]["shareProfileCard"] = False  # R95: share-profile card with QR on Glow Profile (vibeloop7), OFF until the admin turns it on
BASE["features"]["mediaViewer"] = False  # one photo/video viewer: swipe through a set, zoom, rotate (design A). Off = today's viewer
BASE["features"]["navV2"] = False  # V2 §0.2 tab sets (vlq #350): GLOW Today/Explore/Create/Spaces/Me, HUSH Inbox/Rooms/Work/Vault/Me
BASE["features"]["hushToGlow"] = False  # #368: long-press your OWN photo/video in a Hush chat's media → post a public copy to Glow (explicit, confirm)
BASE["features"]["trendcheck"] = False  # vlq #374: the "What's In" / Trendcheck feature-status page is for staff/testing; OFF hides it from Me
BASE["features"]["blinkRichReplies"] = False  # vlq #372: reply to a Blink with photo/video/file/GIF, voice or a template (same checks as chat)
BASE["features"]["loopBattles"] = False  # A/L3 Loop Battles (loop_battles.py)
BASE["features"]["magicLooks"] = False  # R150: one-tap looks (travel, outing, mood, season) on photos, Blinks and Hush stickers; needs lookRecipes for photos
BASE["features"]["placeLooks"] = False  # 27 Dec: one-tap looks by the kind of place (hill station, seaside, temple town…) inside the one-tap looks; own drawings, the town only from what the person typed
BASE["features"]["snapLooks"] = False  # R150: a Zap carries its lens, words and town to the other person (needs lookRecipes for drawings)
BASE["features"]["zapTools"] = False  # ONE LIST 574: gallery, zoom and flash in the Zap camera (the app only)
BASE["features"].setdefault("webKeyWrap", False)  # L1513: in the browser the E2EE key pair is kept wrapped by a non-extractable key (mobile/src/chat/keyWrap.ts)
BASE["features"].setdefault("sealedCache", False)  # L1512: the phone keeps its offline chat cache sealed with a key in the device keychain (mobile/src/chat/cacheSeal.ts)
BASE["features"]["typingThemes"] = False  # R150: colours for the Hush typing area
BASE["features"]["stickerStudio"] = False  # V2: people make their own Hush stickers
BASE["features"]["appIcons"] = False  # EM-04-040: alternate app icons (needs a store build with expo-alternate-app-icons)
BASE["features"]["brandDrops"] = False  # SOC-122: off until marketing turns it on (public rail + brand page drops)
BASE["features"]["webSealOpenApp"] = False  # 41 decisions #16: a browser that can't keep a chat key safely shows "open in the app" (app side only)
BASE["features"]["chatAutoBackup"] = False  # vl5 audit #3: daily automatic backup on the phone (needs chatBackup); cloud is owner-blocked
BASE["features"]["chatBackup"] = False  # EM-12-060: passphrase-locked backup file kept by the user (app side only; off until checked on devices)
BASE["features"]["vibeQuest"] = False  # R167.11 VibeQuest: missions (tab vibeloop4) and place check-ins (vibeloop8), OFF
BASE["features"]["vibeSphere"] = False  # R167.2 (vibeloop8): one page over what exists (Orbit, my Hoods, places with activity); counts only
BASE["features"]["vibeBridge"] = False  # R167.19 (vibeloop8): one hub of opportunities over what exists; counts for leads
BASE["features"]["worldWindow"] = False  # L484 (vibeloop4): Discover shows what another state the person picks is watching (public posts, k-anonymous counts)
from .next_phase import NEW_KEYS as _NP_KEYS   # next phase (owner 21 Dec): 45 new switches, all OFF, next release only
for _k in _NP_KEYS: BASE["features"].setdefault(_k, False)
from .ideas26 import NEW_KEYS as _I26   # the 21 features of 26 Dec (vibeloop4), all OFF
for _k in _I26: BASE["features"].setdefault(_k, False)
from .social_engines import NEW_KEYS as _SE   # the social engines, lenses and filters of 26 Dec (vibeloop10), all OFF
for _k in _SE: BASE["features"].setdefault(_k, False)
from .engines26 import NEW_KEYS as _E26   # the new engines of 26 Dec (vibeloop9), all OFF
for _k in _E26: BASE["features"].setdefault(_k, False)
from .handy_keys import NEW_KEYS as _HK   # Handy answers, owner's yes 26 Dec (vibeloop4): one main switch and one for each part, all OFF
for _k in _HK: BASE["features"].setdefault(_k, False)
from .engines27 import NEW_KEYS as _E27   # the live engines of 26 Dec (LoopVib15), all OFF
for _k in _E27: BASE["features"].setdefault(_k, False)
BASE["features"].setdefault("avatarWorkshop", False)     # LoopVib15: staff have invented 3D people drawn by a program the owner puts on the server (people3d.py)
BASE["features"].setdefault("myAvatar", False)     # owner 26 Dec (LoopVib15): a person's own avatar from their own photo, worked out on the phone (my_avatar.py)
from .me3d_keys import NEW_KEYS as _M3; [BASE["features"].setdefault(_k, False) for _k in _M3]     # owner 27 Dec (LoopVib15): my 3D person, the page with our 36 moving people, OFF
BASE["features"].setdefault("avatarUse", False); BASE["features"].setdefault("studioVoice", False)     # what is made with it or with our drawn people, and words read aloud (avatar_use.py, studio_voice.py)
BASE["features"].setdefault("postLinks", False)     # owner 21 Dec (next phase): a website on a photo/video/post, shown as a link bar (vibeloop3)
BASE["features"].setdefault("inAppBrowser", False)  # owner 21 Dec (next phase): links open in a sheet inside the app (posts and Hush), after the link check (vibeloop3)
BASE["features"]["placeBlinks"] = False  # L1327 (vibeloop4): "Blinks from <place>": live Blinks for everyone with that place name; never under-18s, never coordinates
BASE["features"]["starUnstar"] = False  # R72 (vibeloop4): an Unstar button in the Star Box; the row fades out (hush.r72_hush_chats_unstar_fade)
BASE["features"]["callMissedLabel"] = False  # R72 (vibeloop4): a MISSED label on missed incoming calls in the Ring Log (hush.r72_hush_calls_missed_call_tint)
BASE["features"]["callLogSwipe"] = False  # R72 (vibeloop4): swipe a Ring Log row left for Call back (hush.r72_hush_calls_call_back_slide)
BASE["features"]["chatDateChips"] = False  # R72 (vibeloop4): Today / Yesterday / date chips between days in a chat (hush.r72_hush_messages_date_chip_float)
BASE["features"]["chatUnreadDivider"] = False  # R72 (vibeloop4): an "Unread messages" line where the unread ones start, fixed when the chat opens (hush.r72_hush_messages_new_messages_divider)
BASE["features"]["callControlsAutoHide"] = False  # R72 (vibeloop4): a watched video call hides its buttons after 4 s, a tap shows them; never with a screen reader (hush.r72_hush_calls_call_controls_auto_hide)
BASE["features"]["callSwipeAnswer"] = False  # R72 (vibeloop4): slide to answer instead of the Answer button; a tap or a screen reader still answers (hush.r72_hush_calls_swipe_to_answer_track)
BASE["features"]["expenseSettled"] = False  # R72 (vibeloop1, 5 Dec): a hand-made "Settled" mark on a card shared in a chat, with who and when, can be undone; no money, no balance (hush.r72_squad_moods_hoods_settle_up_stamp)
BASE["features"]["autoCaptions"] = False  # #98: off until CPU on the staging box is measured
BASE["features"]["cutroomLooks"] = False  # ONE LIST 579: transitions and video shapes in Join clips
BASE["features"]["cutroomMix"] = False  # #299 Cutroom music + voice-over mixing (render worker) — off until CPU on staging is measured
BASE["features"]["leadForms"] = False  # HGV2-13 lead forms (routes_leadforms.py) — off until the app builder ships
BASE["features"]["leadFormWords"] = False   # R114: lead forms may not ask for Aadhaar, PAN, bank, passwords, caste, religion or health (lead_words.py)
BASE["features"].update({"publicSite.sharePage": False, "publicSite.discover": False, "publicSite.embed": False, "publicSite.player": False, "publicSite.webApp": False, "publicSite.views": False})     # owner docs B 58 + 61 (public_discover.py)
BASE["features"]["adsDelivery"] = False     # R114: advertisers see why their ad did or did not show (ads_delivery.py)
BASE["features"]["leadFormReview"] = False  # R114 (vibeloop1): a new or edited lead form is "held" until staff approve it
BASE["features"]["adsOutcomeBilling"] = False  # R135 §8 pay per lead / install / download (vibeloop8)
BASE.setdefault("limits", {})["outcomeDisputeDays"] = 7   # R135 §8 (app-config limits)
for _k in ("trust", "trustVault", "realmark", "trustcheck", "sealsGlow", "sealsHush", "professionPlans"): BASE["features"].setdefault(_k, False)  # R123 Trust & Seals (vibeloop8)
BASE["features"].update({"quietDays": False, "pushBundles": False})  # audit E/039 quiet hours per night, E/036 Glow pushes in bundles
BASE["features"].setdefault("officialMeetings", True)  # ON: the released app always had meetings. OFF: no new meetings, interviews or bookings
BASE["features"].setdefault("meetingPages", False)  # setting up meetings and interviews in the app, and a page per meeting
BASE["features"].setdefault("mojiFavs", False)  # E/079 favourite BubbleMojis, kept on the phone
BASE["features"].setdefault("uploadHealthGate", False)  # gap L1544: a video upload is refused while ffmpeg/ffprobe are missing (media_ready.py)
BASE["features"].setdefault("voiceSearch", False)  # owner, 8 Dec: search by speaking; the words are made on the phone, no sound is sent
BASE["features"].setdefault("searchMoreTypes", False)  # gap L362: open jobs and businesses with a live page in Glow search (search_v3.MORE)
BASE["features"].setdefault("partnerHubRoles", False)  # R169 §9: Marketing Manager and Customer Support roles in a business team (biz_access.NEW_ROLES)
BASE["features"].setdefault("adPools", False)  # R170 (a): house campaigns of owned products, never charged (ad_pools.py)
BASE["features"].setdefault("adZones", False)  # R170 (c): named ad zones with their own rules (ad_zone_rules.py)
BASE["features"]["adsManagerApp"] = False      # step 2 of the Ads Manager plan: the separate Ads Manager app (ads-manager/, mobile) is shown only while ON; needs adsManager
for _k in ("adsEasy", "adsHold", "adsSlots", "adsSlotPrices", "adsAge", "adsGender", "adsDevice", "adsReadLang", "adsSmallZones", "adsRajiFill", "adsCircle", "adsDayReports", "adsFormatPage", "adsFestival", "adsOffer", "adsReach", "adsVersions"): BASE["features"].setdefault(_k, False)      # small-shop ads (owner 14 Dec, shop_ads.py): each its own switch, needs adsManager
BASE["features"]["adsBudgetChange"] = False      # R177: owners change a running campaign budget (campaign_budget.py); raises by the owner only, large raises need a second person
# R186 Learn Route (owner, 8 Dec): every switch OFF until the owner turns it on; the master and the platform switches gate the rest
BASE["features"].setdefault("learnRoute", False)
BASE["features"].setdefault("learnRouteMobile", False)
BASE["features"].setdefault("learnRouteWeb", False)
BASE["features"].setdefault("learnRouteLanding", False)
BASE["features"].setdefault("learnRouteAdsWeb", False)
BASE["features"].setdefault("learnRouteAdsMobile", False)
BASE["features"].setdefault("learnRouteSearch", False)
BASE["features"].setdefault("learnRoutePhysical", False)
BASE["features"].setdefault("learnRouteOnline", False)
BASE["features"].setdefault("learnRouteNavigate", False)
BASE["features"].setdefault("learnRouteMap", False)
BASE["features"].setdefault("learnRoutePlanner", False)
BASE["features"].setdefault("learnRouteSaved", False)
BASE["features"].setdefault("learnRouteFree", False)
BASE["features"].setdefault("learnRoutePaid", False)
BASE["features"].setdefault("learnRouteFeatured", False)
BASE["features"].setdefault("learnRouteHush", False)
BASE["features"].setdefault("learnRouteGlow", False)
BASE["features"].setdefault("learnRouteNotify", False)
BASE["features"].setdefault("learnRouteAds", False)
BASE["features"].setdefault("adGroups", False)  # L1549: ad groups inside a campaign (ad_groups.py)
BASE["features"].setdefault("adCoupons", False)  # L1485: promo codes that give ad credit (coupons.py)
BASE["features"].setdefault("bizWebhooks", False)  # L277: outbound signed webhooks for businesses (biz_webhooks.py)
BASE["features"].setdefault("riskCases", False)  # owner 20 Dec: fraud case desk (risk_cases.py)
BASE["features"].setdefault("devDocs", False)  # owner 20 Dec: developer page, docs only (dev_docs.py)
BASE["features"].setdefault("rulePrecedence", False)  # owner 20 Dec: the owner's layer order + security/legal settings fixed globally (scope_keys spec)
BASE["features"].setdefault("configPropagation", False)  # owner 20 Dec: the propagation board (config_propagation.py)
BASE["features"].setdefault("approvalFlows", False)  # owner 20 Dec: approval steps (approval_flows.py)
BASE["features"].setdefault("emojiKeyboard", False)  # owner 4 Dec: our drawn emojis typed into chat, comments and posts (older apps show the normal emoji)
BASE.setdefault("emojiKeyboard", {"packs": ["vibe", "bubble", "icon"], "words": {}})  # packs shown: vibe = VibeMoji, bubble = BubbleMoji, icon = our line icons; none = all. words: staff's own suggestions, {"chai": ["b12", "i5"]}
BASE.setdefault("landingHelpAskSettings", {"langs": ["en", "hi", "ta", "hinglish"]})  # Ask LoopVib (decision 9): which language chips the help box shows; unknown codes are dropped
BASE["features"].setdefault("videoLooks", False)   # owner 21 Dec: the new Videos page looks A-D (vibeloop7 + vibeloop3), OFF = today
BASE["features"].setdefault("videoFonts", False)   # owner 22 Dec (vibeloop7 tab): four free fonts for Videos, OFF = the phone font
BASE.setdefault("videoLook", {"look": "A", "perPerson": False, "font": ""})   # admin: default look A Clean, B Glass, C Bold minimal, D Cinematic; font: "" phone font | jakarta | outfit | manrope | sora; perPerson lets each person pick in Settings
BASE["features"].setdefault("landingHelpAsk", False)  # owner 4 Dec: help box on the landing site, answers only from our help articles (own model)
# Landing website parts the admin can switch off (Switch Desk; vibeloop7's admin audit, 6 Dec). Released, so ON; web_properties tells the site which are off.
for _k in ("landingContact", "landingLogin", "landingSignup", "landingTour", "landingFaq", "landingOtherApps"): BASE["features"].setdefault(_k, True)
BASE["features"].setdefault("landingSkyline", False)   # R190: the public website in the Skyline design; OFF by default (needs skyline)
BASE["features"].setdefault("mineSearch", False)  # E/085 own notes, plans and saved Drops in Search
BASE.setdefault("limits", {}).update({"businessPlanSeats": 5, "businessPlanUpdates": 5, "accountsPerPhone": 5}); BASE["features"].setdefault("phoneAccounts", False); BASE["features"].setdefault("accountTypes", True); BASE["features"].setdefault("businessPlans", False); BASE["features"].setdefault("businessPage", False)  # R153 business profile (business_page.py)
BASE["features"].setdefault("myPlans", False)  # the app's notes & plans screen
BASE["features"].setdefault("viewOnceMark", False)  # the viewer's own name, faint across view-once photos and videos
BASE["features"].setdefault("callRelay", False)  # people may hide their network address in calls (needs a TURN relay)
BASE["features"].setdefault("dualCamera", False)  # M15 front and back camera in one picture
BASE["features"].setdefault("dualFrame", False)  # ONE LIST 1072: two picked photos shown as one picture
BASE["features"].setdefault("filterCatalog", False)  # one filter catalog (preview: 71 photo filters, 54 video presets) + lenses + magic filters, admin Filter manager (filter_catalog.py)
BASE["features"]["groupCallRooms"] = False  # #298 group-call lobby / host controls / screen share / SFU above 6 — off by default
BASE["features"]["sealed"] = False  # #54 Sealed E2EE key directory (routes_sealed.py) — off until the client library ships and is reviewed
BASE["features"]["blueprint"] = False  # EM-03 server-driven screens (routes_blueprint.py) — off until the app renderer ships
for _k in ("lifeReel", "broadcastChannels", "shoppingTags"): BASE["features"].setdefault(_k, True)
# ^ their gates already ran as ON because the name was missing (realtime.feature: missing = on). Same value, but now a hold, mode, rollout
#   or layer can reach them. Whether they should be OFF by default is the owner's choice.
# asked by the server (noticeGrouping) or by the app alone, and ON because the name was missing: same effect, now with a switch. feature_registry.APP_ONLY_ON
for _k in ("noticeGrouping", "chatCopy", "chatExport", "emojiSuggest", "hopBack", "outbox", "phrasebook", "quickPolish", "slashCommands", "smartChips"): BASE["features"].setdefault(_k, True)
# new sections (owner, 30 Nov): OFF. feature_registry.NEW_OFF
for _k in ("worthit", "worthitBest", "worthitReviews", "worthitShops", "priceCompare", "partnerReviews", "oneTap", "oneTapFood", "oneTapRide", "oneTapParcel", "oneTapGrocery", "oneTapFlights",
           "oneTapHotels", "oneTapGifts", "oneTapDeals", "oneTapOrders", "location",
           "hinglishTyping", "tanglishTyping", "indicTyping", "ticketAutoCategory", "learnReadNext", "mediaHelpers", "mediaSizes"): BASE["features"].setdefault(_k, False)
from .loop_modules import MODULES as _LOOP_MODULES  # noqa: E402  R155
for _k in _LOOP_MODULES: BASE["features"].setdefault(_k, False)
BASE["features"]["qrTokens"] = False  # HGV2-09 scoped QR invite tokens (routes_qr.py) — off until the app scanner ships
BASE["features"]["savedSearches"] = False  # ONE LIST 923 saved searches (routes_saved_search.py) — off until an admin switches it on
BASE["features"]["scheduledLive"] = False  # ONE LIST 1016 scheduled live (routes_live_schedule.py) — off until an admin switches it on
BASE["features"]["chatExport"] = False  # R21 chat PDF export (routes_chat_export.py) — off until an admin switches it on
BASE["features"].setdefault("trustAutoDecide", False)  # owner 12 Dec: a genuine proof is accepted by itself; a bad number is asked again
BASE["features"].setdefault("invoiceRegister", False)  # R193: one invoice register for finance
BASE["features"].setdefault("invoiceNotice", False)  # R193: in-app notice when a payment's receipt is ready
BASE["features"].setdefault("shopShipping", False)  # owner decision 5: physical goods delivered (address, shipped, received) after seller KYC
BASE["features"].setdefault("earlyAccess", False)  # L1415 creator early access (owner 41 decisions)
BASE["features"].setdefault("adsPerson", True)  # owner 12 Dec: ON = this person may run ads; staff turn it OFF per person, region or role (ad_limits)
BASE["features"].setdefault("taxRules", False)  # owner decision 2 (12 Dec): TDS/TCS, SAC per category, promo credit booking
BASE["features"].setdefault("glowWeb", False)  # owner 21 Dec: public Glow videos page on the website (/_site/videos)
BASE["features"].setdefault("webOfflineShell", False)  # 27 Dec: the web app opens without a network (its own page and build files kept by a small worker; mobile/public/sw.js)
BASE["features"].setdefault("lookVersions", False)  # 27 Dec: versions of a website's look, drafts, go live and go back (look_versions.py)
BASE["features"].setdefault("rjiLinkCheck", False)  # vl9 21 Dec idea: RAJI: link safety check, OFF
BASE["features"].setdefault("linkShopPrice", False)  # vl9 21 Dec idea: Shop price on links, OFF
BASE["features"].setdefault("speedAlert", False)  # vl9 21 Dec idea: VibeMap: speed alert, OFF
BASE["features"].setdefault("photo360", False)  # vl9 21 Dec idea: 360 photos, OFF
BASE["features"].setdefault("mapFlyThrough", False)  # vl9 21 Dec idea: VibeMap: fly around in 3D, OFF
BASE["features"].setdefault("mapOfflineSize", False)  # vl9 21 Dec idea: VibeMap: offline size, OFF
BASE["features"].setdefault("mapHours", False)  # vl9 21 Dec idea: VibeMap: temple and market hours, OFF
BASE["features"].setdefault("mapCrowds", False)  # vl9 21 Dec idea: VibeMap: festival crowds, OFF
BASE["features"].setdefault("landingStories", False)  # vl9 21 Dec idea: Website: creator stories, OFF
BASE["features"].setdefault("landingLanguages", False)  # vl9 21 Dec idea: Website: language picker, OFF
BASE["features"].setdefault("landingRing", False)  # owner 26 Dec: the website's new look, OFF
BASE["features"].setdefault("landingStudio", False)  # 27 Dec: Website: Studio page sections (picture, video, voice, 3D person), OFF
BASE["features"].setdefault("landingCounter", False)  # vl9 21 Dec idea: Website: people count, OFF
BASE["features"].setdefault("deadLinks", False)  # vl9 21 Dec idea: Dead-link notice, OFF
BASE["features"].setdefault("linkStats", False)  # vl9 21 Dec idea: Short link opens, OFF
BASE["features"].setdefault("shortLinks", False)  # vl9 21 Dec idea: Short links, OFF
BASE["features"].setdefault("readLater", False)  # vl9 21 Dec idea: Read later, OFF
BASE["features"].setdefault("linkCardStyle", False)  # vl9 21 Dec idea: Link card look, OFF
BASE["features"].setdefault("landingDownloadQr", False)  # vl9 21 Dec idea: Website: QR on the download page, OFF
BASE["features"].setdefault("webSplitView", False)  # vl9 21 Dec idea: Web: chat list and chat side by side, OFF
BASE["features"].setdefault("webPopOut", False)  # vl9 21 Dec idea: Web: chat in a new window, OFF
BASE["features"].setdefault("webDragDrop", False)  # vl9 21 Dec idea: Web: drop files to post, OFF
BASE["features"].setdefault("webLargeText", False)  # vl9 21 Dec idea: Web: text size keys, OFF
BASE["features"].setdefault("webDesktopNotices", False)  # vl9 21 Dec idea: Web: desktop notices, OFF
BASE["features"].setdefault("webShortcuts", False)  # vl9 21 Dec idea: Web: keyboard keys, OFF
BASE["features"].setdefault("landingPartners", False)  # vl9 21 Dec idea: Website: partner page, OFF
BASE["features"].setdefault("landingA11y", False)  # vl9 21 Dec idea: Website: accessibility page, OFF
BASE["features"].setdefault("landingStatus", False)  # vl9 21 Dec idea: Website: status page, OFF
BASE["features"].setdefault("landingPress", False)  # vl9 21 Dec idea: Website: press kit, OFF
BASE["features"].setdefault("landingSearch", False)  # vl3 26 Dec, S10.4: a search on the website over its own pages and questions, OFF
BASE["features"].setdefault("landingCompare", False)  # vl9 21 Dec idea: Website: what makes LoopVib different, OFF
BASE["features"].setdefault("sitesForms", False)  # vl9 21 Dec idea: Sites: contact form, OFF
BASE["features"].setdefault("sitesAnalytics", False)  # vl9 21 Dec idea: Sites: page opens, OFF
BASE["features"].setdefault("sitesSeo", False)  # vl9 21 Dec idea: Sites: search text, OFF
BASE["features"].setdefault("sitesDomains", False)  # vl9 21 Dec idea: Sites: your own domain, OFF
BASE["features"].setdefault("sitesVersions", False)  # vl9 21 Dec idea: Sites: versions and backup, OFF
BASE["features"].setdefault("sitesRaji", False)  # vl9 21 Dec idea: RAJI help for Sites, OFF
BASE["features"].setdefault("sitesPrint", False)  # vl9 21 Dec idea: Print a site or card, OFF
BASE["features"].setdefault("sitesDownloads", False)  # vl9 21 Dec idea: Site downloads, OFF
BASE["features"].setdefault("sitesIdCards", False)  # vl9 21 Dec idea: Staff and event ID cards, OFF
BASE["features"].setdefault("sitesCards", False)  # vl9 21 Dec idea: Visiting cards, OFF
BASE["features"].setdefault("sitesBio", False)  # vl9 21 Dec idea: Link in bio, OFF
BASE["features"].setdefault("sitesBusiness", False)  # vl9 21 Dec idea: Business and portfolio sites, OFF
BASE["features"].setdefault("sitesResume", False)  # vl9 21 Dec idea: Resume websites, OFF
BASE["features"].setdefault("sites", False)  # vl9 21 Dec idea: LoopVib Sites, OFF
BASE["features"].setdefault("siteReport", False)  # vl9 21 Dec idea: Website: report without signing in, OFF
BASE["features"].setdefault("siteCalm", False)  # vl9 21 Dec idea: Website: Calm page, OFF
BASE["features"].setdefault("siteTheatre", False)  # vl9 21 Dec idea: Website: theatre mode, OFF
BASE["features"].setdefault("siteFestivals", False)  # vl9 21 Dec idea: Website: festival pages, OFF
BASE["features"].setdefault("siteClipShare", False)  # vl9 21 Dec idea: Website: share from a moment, OFF
BASE["features"].setdefault("siteTranscript", False)  # vl9 21 Dec idea: Website: transcript, OFF
BASE["features"].setdefault("sitePlaylists", False)  # vl9 21 Dec idea: Website: public collections, OFF
BASE["features"].setdefault("siteStateShelf", False)  # vl9 21 Dec idea: Website: creators by state, OFF
BASE["features"].setdefault("siteLangFilter", False)  # vl9 21 Dec idea: Website: language chips, OFF
BASE["features"].setdefault("siteLive", False)  # vl9 21 Dec idea: Website: Live now, OFF
BASE["features"].setdefault("siteChapters", False)  # vl9 21 Dec idea: Website: chapters, OFF
BASE["features"].setdefault("madeInDharmapuri", False)  # idea 12 (owner yes 21 Dec): the monthly local-business story on the website (page "local")
BASE["features"].setdefault("campaignMirror", False)  # 41 decisions #32: a campaign placed on "web" also shows on the public site (promotions.mirror)
BASE["features"].setdefault("adsMoreBids", False)  # vl5 audit #44: CPA, CPE, flat per-day and whole-run bids (ads_auction, ad_outcomes)
BASE["features"].setdefault("forgotPassword", False)  # vl5 audit #31: self-service forgot password by email/phone code (password_forgot.py)
BASE["features"].setdefault("leadChat", False)  # owner 12 Dec leads part B: chat with a lead (Hush/Glow), a group per lead form
BASE["features"].setdefault("rjiPricesLimits", False)  # 16 Dec, OFF: RAJI prices for an area or one person, and monthly, talking-time, length and at-once limits
for _k in ("planPause", "buyerGstin", "debitNotes", "creditsLow"): BASE["features"].setdefault(_k, False)  # 16 Dec, OFF: plan_pause.py, buyer_gst.py, debit_notes.py
BASE["features"].setdefault("payNotDone", False); BASE["features"].setdefault("payMail", False); BASE["features"].update({k: False for k in ("ownBills", "ownBillsFiles", "ownBillsOffice", "ownBillsShare")})  # 16 Dec, OFF: notices about a payment (pay_notices.py)
BASE["features"].setdefault("proformaInvoice", False)  # 16 Dec, OFF: a proforma invoice PDF for a payment that is started and not paid yet
BASE["features"].setdefault("invoicePdf", False)  # R193: download a receipt or tax invoice as PDF
BASE["features"].setdefault("adsPrepayFull", False)  # R191: a per-impression campaign starts only when the wallet covers its whole budget
BASE["features"].setdefault("adworks.ctaByGoal", False)  # R191 part 6: an ad's button must fit its campaign goal (routes_ad_creatives.CTA_GOALS)
BASE["features"].setdefault("rootedWarning", False)  # L1528: a warning in Login & security when the phone looks rooted/jailbroken (expo-device)
BASE["features"].setdefault("chatPhotos", True)  # R184 item 4: photos in chats (released: ON)
BASE["features"].setdefault("chatVideos", True)  # R184 item 4: videos in chats (released: ON)
BASE["features"].setdefault("chatDocuments", True)  # R184 item 4: documents in chats (released: ON)
BASE["features"].setdefault("chatContacts", True)  # R184 item 4: sharing a contact card in a chat (released: ON)
BASE["features"].setdefault("playerSpeedChip", True)  # R184 item 3: the speed chip in the players (app-enforced: presentation)
BASE["features"].setdefault("playerAutoplay", True)  # R184 item 3: autoplay in the players (app-enforced)
BASE["features"].setdefault("playerSoundOn", True)  # R184 item 3: sound on when a video starts (today: on; app-enforced)
BASE["features"].setdefault("playerCaptions", False)  # R184 item 3: the captions toggle in the player (NEW: OFF); autoCaptions is the generator
BASE["features"].setdefault("postsSave", True)  # R184 item 2, posts: saving a post to your account (released surface: ON). Taking a save off always works.
BASE["features"].setdefault("flicksDownloads", False)  # R184 item 1: Flicks downloads (new surface: OFF; the routes are R187 section 20, bg vibeloop4)
BASE["features"].setdefault("storiesDownloads", False)  # R184 item 1: Stories downloads (new surface: OFF; the routes are R187 section 20, bg vibeloop4)
BASE["features"].setdefault("postsDownloads", True)  # R184 item 1, posts: a per-surface switch on top of mediaDownloads (released surface: ON, so nothing changes for accounts that have mediaDownloads on)
BASE["features"].setdefault("adsManagerApp", False)  # R180: the Ads Manager section inside the main app (mobile Profile); OFF until the owner turns it on
BASE["features"]["piiEncrypted"] = False  # R113 lookups by the email/phone blind index (pii.py); ON only after the backfill is verified (owner)
BASE["features"]["staff_scopes"] = False  # R136 item 6: per-staff read-only/draft-only/approve/money/export/campaigns/end date (staff_security.enforce_scope)
# R132 + R114 Ads Manager web (Glow side only; the web reads features[k] === true): all OFF until the owner turns them on
# vibeloop7's admin-switch audit: each released Ads Manager page gets its own switch, ON as released (adsManager still closes them all)
BASE["features"].update(dict.fromkeys(("adworks.compose", "adworks.audiences", "adworks.installs", "adworks.creativeLibrary", "adworks.team", "adworks.hushLanding", "adworks.leadsInbox", "adworks.placeRadius"), True))
BASE["features"].update(dict.fromkeys(("adworks.newCampaigns", "adworks.walletTopup"), True))   # 12 Dec coverage sweep: starting a campaign and adding money, ON as released; running campaigns, bills and invoices stay open
BASE["features"]["adworks.planner"] = False      # L1044 / L926 Campaign Planner: a month calendar of the business's own campaigns (web Ads Manager), OFF
BASE["features"]["shopGoodsFirst"] = False      # 26 Dec: the Shop opens with kinds, products near you and offers; my orders, shops and the rest come after, OFF
BASE["features"]["adworks.simple"] = False      # 26 Dec: short first form, menu of five parts, the ad beside the form, lists instead of typed IDs (web Ads Manager), OFF
BASE["features"]["adworks.ringLook"] = False      # 26 Dec: the owner's new look on the web Ads Manager and business pages (web/src/newlook.css), OFF
BASE["features"]["adworks.brandSwitch"] = False      # L347 BrandSwitch: work on one brand at a time in the web Ads Manager, OFF
BASE["features"].update({"adworks.appeals": False, "adworks.audienceReport": False, "adworks.abTests": False, "adworks.teamRoles": False, "adworks.testEvents": False})     # last of the owner's 18 advertiser portal screens (web/src/portal.tsx)
for _k in ("adworks.trustcheck", "adworks.advertiserType", "adworks.studioCreatives", "adworks.trustedSeal", "adworks.looks", "adworks.autosave", "adworks.measure", "adworks.adLibrary", "adworks.adLibraryPublic", "adworks.linkRecheck"):
    BASE["features"].setdefault(_k, False)
BASE["features"].update(dict.fromkeys(("groupInvites", "collabRequests", "discover", "recall", "postArchive"), True))  # owner 30 Nov: a switch for every section; ON = as today (SECTIONS_WITHOUT_SWITCH_vibeloop2)
BASE["features"].update({k: True for k in ("createHub", "feedPrefs", "library", "loops", "studioFx", "addonsHub", "catalog", "earn", "insights", "keepers",
                                             "levelUp", "memeMaker", "posterMaker") if k not in BASE["features"]})  # the app hides these sections by them (vibeloop4's Gate); ON = as today.
# Never list a name here whose own module sets it OFF (socOriginals, brandEnquiries …): this runs first, so its True would win. tests/test_feature_defaults.py
BASE["features"].setdefault("nearby", False)  # location is admin-only by the owner's word ("dont give this thing user side"): the Nearby section stays off
BASE["features"]["vibeSafe"] = False  # EM-14-019 scam help page: the app reads this name
BASE["features"]["topicFollow"] = False  # ONE LIST 1149 Topic Follow — off until an admin switches it on (routes_topics.py, feed mode=topics)
from . import user_app as _UA  # User App Settings: limits/defaults/access defaults come from one schema

for _k, _v in _UA.base_values().items(): BASE[_k] = {**BASE.get(_k, {}), **_v}
from . import appearance_cfg as _AP  # APPEAR-2: per-module light/dark/system, chat wallpapers, keyboard look (admin-controlled)
BASE["appearance"] = copy.deepcopy(_AP.DEFAULT)
def _p(primary, secondary, accent, bg, ink, nav, tertiary=None, surface="#FFFFFF", radius=None, density="comfy", mod="social"):
    d = {"primary": primary, "secondary": secondary, "accent": accent, "bg": bg, "surface": surface, "ink": ink, "navStyle": nav,
         "radius": radius or ("round" if mod == "social" else "soft"), "density": density}
    if tertiary: d["tertiary"] = tertiary
    return d
THEME_PRESETS = {
    # "studio" (default) = Harbor v6 (MASTER_v6 §3): deep navy brand, cool-grey canvas, one vivid pink-violet accent for
    # creator energy, floating dock with a raised active tab. Money/positive values use the fixed green token (C.money).
    "social": {"studio": _p("#1B2A7A", "#3A3FB8", "#E5488A", "#F3F4F8", "#0E1838", "dock", tertiary="#111A55", radius="soft"),
               "prism": _p("#6C3BFF", "#FF3D9A", "#C8F45A", "#F4F2FA", "#120F24", "pill", tertiary="#FF8A3D"),
               "sunset": _p("#FF5A5F", "#FF9A3D", "#2EC4B6", "#FFF6F0", "#2B1B17", "dock", tertiary="#FFD23F"),
               "ocean": _p("#2563EB", "#06B6D4", "#A3E635", "#F1F6FD", "#0B1B33", "pill", tertiary="#22D3EE")},
    # "mono" (default) = Lagoon v6 for Hush: calm sea-navy brand, teal/sea accent, softer sea-tinted canvas, same dock.
    "chat": {"mono": _p("#173B66", "#0E7C86", "#19A79B", "#F1F6F7", "#0C1E28", "dock", mod="chat"),
             "aqua": _p("#00C2A8", "#14A8E6", "#FFC93C", "#EEF7F5", "#0B1F24", "dock", mod="chat"),
             "midnight": _p("#7C3AED", "#22D3EE", "#F472B6", "#F3F1FF", "#160F2E", "pill", mod="chat"),
             "coral": _p("#FF6B5A", "#FF9F1C", "#2EC4B6", "#FFF4F1", "#2A1410", "dock", mod="chat")},
}
THEME_DEFAULT = {"social": "studio", "chat": "mono"}
BASE["theme"] = {m: {"preset": THEME_DEFAULT[m], **THEME_PRESETS[m][THEME_DEFAULT[m]]} for m in ("social", "chat")}
from . import designs as _DES  # Stage / Aura, admin on/off
BASE["designs"] = dict(_DES.DEFAULT)
from . import safety_rules as _SAF  # R132: locked safety rules (stricter only)
BASE["contentRules"] = {k: (v if not isinstance(v, dict) else {c: dict(a) for c, a in v.items()}) for k, v in _SAF.DEFAULT.items()}
from . import entitlements as _ENT  # R135 §4-6: free/emergency-off keys, watermark policy, paid HD exports
BASE["entitlements"] = dict(_ENT.DEFAULT); BASE["watermark"] = dict(_ENT.WATERMARK); BASE["exports"] = dict(_ENT.EXPORTS); BASE["downloads"] = dict(_ENT.DOWNLOADS)
from . import studio_jobs as _STJ  # R132 Studio tools: per-tool admin switches and limits
BASE["studioTools"] = {k: dict(v) for k, v in _STJ.DEFAULT.items()}
from . import remarks as _REM  # R114 Remarks: admin notes per screen / feature (features.remarks OFF)
BASE["remarks"] = {k: dict(v) for k, v in _REM.DEFAULT.items()}
BASE["features"]["location_consent"] = False  # R144: place at sign-in / switch for ads, opt-in (ad_location.py)
BASE["features"]["location_precise"] = False  # R144: keep a precise point when the person chose precise
BASE["features"]["short_id"] = False  # R138 A: 5-character public IDs (short_id.py)
BASE["features"]["short_id_search"] = False  # R138 A: search by ID
BASE["features"]["emergency_info"] = False  # R138 B: emergency info + break-glass (emergency.py)
BASE["features"]["access_v2"] = False  # R136: the 5-layer access resolver (access.py), OFF = today
BASE["features"]["adCallButton"] = False  # ads: a "Call now" button with the business profile's number, OFF
BASE["features"]["billPreview"] = False  # R136 item 4: what a saved campaign can cost (ads_quote.py), OFF
BASE["features"]["marketingPlans"] = False  # R136 item 5: marketing plans and what was spent (marketing_plans.py), OFF
BASE["features"]["accessRequests"] = False  # R136 item 3: asking staff for a feature (access_requests.py), OFF
BASE["features"]["wallet"] = False  # R136: wallet credits, not cash (wallet.py), OFF
BASE["wallet"] = {"eligible": []}  # R136: categories credits may pay for (empty = none)
BASE["features"]["teamSpaces"] = False  # R132 screen 55: a group as a team space (only captains share media, downloads off)
BASE["features"]["groupOwnerAccept"] = False  # audit B/16: a new group owner accepts, the old one re-confirms identity
BASE["features"]["commentFilters"] = False  # audit C4: hold comments of non-followers and new accounts
BASE["features"]["roomTemplates"] = False  # audit B/13: several group rooms from a template
BASE["features"]["boostSeen"] = False  # owner decision 51: boosts are charged when seen; ON only once the app reports it
BASE["features"]["vibemojiPictures"] = False  # V4: VibeMoji with a picture staff uploaded (vibemoji_art.py)
BASE["features"]["soundClips"] = False  # Soundlab: crop a song, take the audio out of a video (sound_clip.py)
BASE["features"]["motionLibrary"] = False  # R132 screen 23: 220 ready movements in Studio effects (motion_presets.py, studio_fx.py op=preset)
BASE["features"]["studioJobs"] = False  # R132 Studio job queue: exports up to 4K, converters, cutters, import (studio_jobs.py); engines are downloads (owner yes)
BASE["features"]["studioWrite"] = False  # R132 screens 26, 71: a first script, caption, title or description from our own text model (studio_write.py)
BASE["features"].setdefault("adworks.studioCreatives", False)  # R132: Studio-made creatives in the Ads Manager library (vibeloop3 web)
BASE["features"]["safetyWords"] = False  # R127: word check of public text, for staff review only (safety_words.py)
BASE["features"]["safetyRules"] = False  # R132 safety rules, alerts, actions (safety_rules.py); OFF until a detector and the staff screens exist
BASE["features"]["sealedGroups"] = False  # R23: Sealed (Megolm) in GROUP chats, on top of features.sealed; OFF until the legal r.4(2) sign-off and the app half are proven
BASE["features"]["messageInfo"] = False  # R114 port: message info (who got / read my message), OFF until an admin turns it on
BASE["features"]["notifyLook"] = False  # owner GO 15 Dec: LoopVib logo + source label + reply/read + grouping + badge + lock-screen privacy on notifications (notify_look.py); OFF until an admin turns it on
BASE["features"]["pushCounts"] = False  # a Hush message push says how many wait in that chat ("3 new messages"); OFF until an admin turns it on
BASE["features"]["phoneColors"] = False  # curated 060: a person may keep their own colours on the phone only; OFF until an admin turns it on
BASE["features"]["remarks"] = False  # R114 Remarks shown by the apps (vibeloop5 admin page, vibeloop4 Gate/NotReady); OFF until an admin turns it on
BASE["features"]["postVersions"] = False  # R187 §19 (bg vibeloop4): replacing a Drop's media keeps the old media as a version and marks "Media updated"; OFF until an admin turns it on
BASE["features"]["draftsRecovery"] = False  # R187 §17 (bg vibeloop4): the composer keeps a copy on the phone and offers Continue where you left off after a close, crash or restart; OFF until an admin turns it on
BASE["features"]["feedPrecompute"] = False  # scale (vl9 13 Dec): For You reads a worker-kept candidate pool and pages by keyset (feed_scale.py); OFF = the SQL path as before
# R112: ON in the code defaults; staff can still turn each one OFF. Source: the owner, 2 Dec 2026 19:34 IST (vibeloop4's chat), asked us to follow our own
# recommendation for features that were OFF. They named no features: this list is our recommendation, and the owner confirms it before any deploy.
# Left OFF on purpose: chatExport (a chat's messages, the other person's too, leave the platform as a file; also waits on the Indian-script font pack, R21),
# and gameRewards, rewardBadge and rewardSkin until a lawyer has checked Game Rewards (rewards already given stay with their owners).
# blinkRichReplies (vlq #372) was taken out again: it is not in the released app (android-prod-2026120202) and the owner has not approved it, so it stays OFF.
R112_ON = ("tabEditor", "emojiSections", "smartFolders", "catchUp", "commentThreads", "mentionSuggest", "shareProfileCard",
           "silentMessages", "creatorHeart", "savedSearches", "topicFollow", "wellbeing", "adworks.ai", "adworks.learn")
R112_MOTION_ON = json.loads(__import__("pathlib").Path(__file__).with_name("data").joinpath("r112_motion_on.json").read_text(encoding="utf-8"))   # vibeloop3's 199 proven web places
BASE["motion"] = copy.deepcopy(BASE["motion"]); BASE["motion"]["places"].update(dict.fromkeys(R112_MOTION_ON, True))   # the other places keep their catalogue default
BASE["designs"].update(dict.fromkeys(_DES.SIX, True))   # R112: every look can be picked; default stays "current" and userChoice True, so nobody's look changes
NAV_STYLES = {"social": {"pill", "dock"}, "chat": {"dock", "pill"}}
THEME_ENUMS = {"radius": {"sharp", "soft", "round"}, "density": {"compact", "comfy"}}
COLOR_KEYS = {"social": ["primary", "secondary", "tertiary", "accent", "bg", "surface", "ink"], "chat": ["primary", "secondary", "accent", "bg", "surface", "ink"]}
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
# EM-04 design tokens (all optional; the app keeps its built-in values when a token is absent)
EXTRA_COLORS = ("border", "button", "buttonInk", "card")
NUM_TOKENS = {"type": {"scale": (0.85, 1.3), "bodySize": (12, 20), "headingWeight": (500, 900), "bodyWeight": (300, 600)},
              "sizes": {"icon": (16, 32), "cardRadius": (0, 32), "buttonRadius": (0, 32), "spacing": (2, 16), "screenPadding": (8, 32)},
              "motion": {"durationMs": (0, 600)}}
VARIANTS = {"header": {"plain", "large", "centered"}, "footer": {"none", "minimal", "links"}, "tab": {"dock", "pill", "underline"},
            "profile": {"grid", "list", "cover"}, "bubble": {"round", "square", "tail"}, "reelOverlay": {"minimal", "full"},
            "storyRing": {"gradient", "solid", "dashed"}, "notification": {"banner", "toast", "card"}}
TRANSITIONS = {"none", "fade", "slide", "scale"}
MEDIA_URL_RE = re.compile(r"^(/media/[\w.-]+|https://\S{1,290})$")

def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True); return (la + 0.05) / (lb + 0.05)

def expand_theme_layer(t):
    """A layer's theme: a module that names a preset gets the preset's values under its own explicit fields."""
    if not isinstance(t, dict): return t
    out = {}
    for m, v in t.items():
        if isinstance(v, dict) and v.get("preset") in THEME_PRESETS.get(m, {}): out[m] = {**THEME_PRESETS[m][v["preset"]], **v}
        else: out[m] = v
    return out
# D3 (owner, 5 Dec): a switch saved under its old name counts, in the same layer, as the new name, unless that layer says the new name
# itself. Holds, modes and rollouts act on the new name afterwards; the old name then mirrors it (feature_registry.ALIASES).
OLD_SWITCH_NAMES = {"game_mokshapatam": "game_snakeladder"}


def _old_names(layer):
    f = layer.get("features") if isinstance(layer, dict) else None
    if not isinstance(f, dict) or not any(o in f and n not in f for o, n in OLD_SWITCH_NAMES.items()): return layer
    return {**layer, "features": {**f, **{n: f[o] for o, n in OLD_SWITCH_NAMES.items() if o in f and n not in f}}}


def _expand(layer):
    layer = _old_names(layer)
    return {**layer, "theme": expand_theme_layer(layer["theme"])} if isinstance(layer, dict) and "theme" in layer else layer
def theme_hash(theme): return hashlib.sha1(json.dumps({k: theme[k] for k in ("social", "chat", "designs") if k in theme}, sort_keys=True).encode(), usedforsecurity=False).hexdigest()[:10]  # cache key, not security

def validate_theme(theme) -> str | None:
    """Validates a (possibly partial) theme override; contrast is checked on the merged result elsewhere."""
    if not isinstance(theme, dict): return "theme must be an object"
    for m, t in theme.items():
        if m not in ("social", "chat"): return f"theme has social and chat only (got {m})"
        if not isinstance(t, dict): return f"theme.{m} must be an object"
        for k, v in t.items():
            if k == "preset":
                if v not in THEME_PRESETS[m]: return f"theme.{m}.preset must be one of {', '.join(THEME_PRESETS[m])}"
            elif k in COLOR_KEYS[m]:
                if not isinstance(v, str) or not HEX_RE.match(v): return f"theme.{m}.{k} must be a #RRGGBB color (got {v!r})"
            elif k == "navStyle":
                if v not in NAV_STYLES[m]: return f"theme.{m}.navStyle must be one of {'|'.join(sorted(NAV_STYLES[m]))}"
            elif k in THEME_ENUMS:
                if v not in THEME_ENUMS[k]: return f"theme.{m}.{k} must be one of {'|'.join(sorted(THEME_ENUMS[k]))}"
            elif k in EXTRA_COLORS:
                if not isinstance(v, str) or not HEX_RE.match(v): return f"theme.{m}.{k} must be a #RRGGBB color (got {v!r})"
            elif k == "gradient":
                if not isinstance(v, list) or not 2 <= len(v) <= 4 or any(not isinstance(x, str) or not HEX_RE.match(x) for x in v): return f"theme.{m}.gradient: 2–4 #RRGGBB colors"
            elif k in NUM_TOKENS:
                if not isinstance(v, dict): return f"theme.{m}.{k} must be an object"
                for t2, x in v.items():
                    if k == "motion" and t2 == "enabled":
                        if not isinstance(x, bool): return f"theme.{m}.motion.enabled is true/false"
                    elif k == "motion" and t2 == "transition":
                        if x not in TRANSITIONS: return f"theme.{m}.motion.transition is one of {'|'.join(sorted(TRANSITIONS))}"
                    elif t2 not in NUM_TOKENS[k]: return f"Unknown theme key: {m}.{k}.{t2}"
                    else:
                        lo, hi = NUM_TOKENS[k][t2]
                        if isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi: return f"theme.{m}.{k}.{t2} must be {lo}–{hi}"
            elif k == "variants":
                if not isinstance(v, dict) or any(t2 not in VARIANTS or x not in VARIANTS[t2] for t2, x in v.items()):
                    return "theme." + m + ".variants: " + "; ".join(f"{a}: {'|'.join(sorted(b))}" for a, b in VARIANTS.items())
            elif k == "dark":
                if not isinstance(v, dict) or set(v) - {"bg", "surface", "ink", "border", "card", "primary"} or any(not isinstance(x, str) or not HEX_RE.match(x) for x in v.values()):
                    return f"theme.{m}.dark: bg, surface, ink, border, card, primary as #RRGGBB"
            elif k == "logo":
                if not isinstance(v, str) or not MEDIA_URL_RE.match(v): return f"theme.{m}.logo is an uploaded /media file or https URL"
            elif k == "splash":
                if not isinstance(v, dict) or set(v) - {"text", "image", "bg"}: return f"theme.{m}.splash: text, image, bg"
                if "text" in v and (not isinstance(v["text"], str) or len(v["text"]) > 60): return f"theme.{m}.splash.text ≤ 60 characters"
                if "image" in v and (not isinstance(v["image"], str) or not MEDIA_URL_RE.match(v["image"])): return f"theme.{m}.splash.image is an uploaded /media file or https URL"
                if "bg" in v and (not isinstance(v["bg"], str) or not HEX_RE.match(v["bg"])): return f"theme.{m}.splash.bg is #RRGGBB"
            else: return f"Unknown theme key: {m}.{k}"
    return None
def check_contrast(theme) -> str | None:
    for m in ("social", "chat"):
        t = theme.get(m, {}); r = contrast(t["ink"], t["bg"])
        if r < 4.5: return f"theme.{m}: text contrast of ink {t['ink']} on bg {t['bg']} is {r:.2f}:1 — must be at least 4.5:1 (WCAG AA)"
        if t.get("button") and t.get("buttonInk") and (r := contrast(t["buttonInk"], t["button"])) < 4.5:
            return f"theme.{m}: button text {t['buttonInk']} on {t['button']} is {r:.2f}:1 — must be at least 4.5:1"
        d = t.get("dark") or {}
        if d.get("ink") and d.get("bg") and (r := contrast(d["ink"], d["bg"])) < 4.5:
            return f"theme.{m}.dark: text {d['ink']} on {d['bg']} is {r:.2f}:1 — must be at least 4.5:1"
        if d.get("primary") and d.get("bg") and (r := contrast(d["primary"], d["bg"])) < 4.5:   # R110: the dark-mode text-primary
            return f"theme.{m}.dark: primary {d['primary']} on {d['bg']} is {r:.2f}:1 — must be at least 4.5:1"
    return None
# Owner 28 Nov 2026: LoopVib is India-only. One country (IN), one currency (INR); zones are Indian regions by state /
# district / PIN. "IN-ALL" is the all-India catch-all (it replaced the old "Rest of world" zone).
COUNTRY = "IN"
DEFAULT_ZONES = {"IN-SOUTH": {"name": "India South", "countries": ["IN"], "states": ["TN", "KA", "KL", "AP", "TS", "PY", "LD", "AN"]},
                 "IN-NORTH": {"name": "India North", "countries": [], "states": ["DL", "UP", "PB", "HR", "RJ", "HP", "JK", "LA", "UK", "CH"]},
                 "IN-WEST": {"name": "India West", "countries": [], "states": ["MH", "GJ", "GA", "DH"]},
                 "IN-EAST": {"name": "India East", "countries": [], "states": ["WB", "OD", "BR", "JH"]},
                 "IN-CENTRAL": {"name": "India Central", "countries": [], "states": ["MP", "CG"]},
                 "IN-NORTHEAST": {"name": "India North-East", "countries": [], "states": ["AS", "AR", "MN", "ML", "MZ", "NL", "SK", "TR"]},
                 "IN-ALL": {"name": "All India", "countries": ["IN", "*"]}}
DEFAULT_SLABS = [{"key": "starter", "name": "Starter", "minFollowers": 0, "maxFollowers": 999}, {"key": "rising", "name": "Rising", "minFollowers": 1000, "maxFollowers": 9999},
                 {"key": "pro", "name": "Pro", "minFollowers": 10000}]
ALL_LANGS = ["en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"]   # every code an admin may turn on (R100)
DEFAULT_LANGS = {"available": ["en"], "default": "en"}      # every other language is OFF until an admin turns it on (owner, 13 Dec)
# Owner 28 Nov 2026 (India-only): the only country layer is country:IN.
LAYER_RE = re.compile(r"^(base|country:IN|zone:[A-Z0-9_-]{1,30}|slab:[a-z0-9_-]{1,30}|lang:[a-z]{2,3}"
                      r"|role:[a-z_]{2,30}|state:[a-z0-9-]{2,40}|city:[a-z0-9-]{2,40}|device:(android|ios|web)|appver:\d{1,3}(\.\d{1,3}){0,2}|plan:[a-z0-9_-]{1,40}|acct:(general|professional|organisation)|mode:(hush|glow)|user:[A-Za-z0-9_]{2,40})$")
# R67 scopes, most general first; a later layer wins: base → country → zone → slab → role → city → device → appver (every one at or below
# the app's version, lowest first) → plan (the person's active subscription plan, R96) → mode (hush | glow: the surface asking, R96) → lang.
# acct (between plan and mode, R132 screen 54): the person's account type, kept by the server (routes_account_mode).
# A user layer is applied last, per person, and can only turn things OFF (master OFF wins). Nobody without a plan/mode value sees any change.
# mode comes from the client (vibeloop5 LOW-2): put only comfort limits in a mode: layer, never a security or abuse ceiling. Uploads are
# held to the section a file is really used in anyway (transfer_limits.upload_cap / fits_section).
SCOPED = ("role:", "city:", "device:", "appver:", "plan:", "acct:", "mode:")
APPVER_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){0,2}$")
USER_NS = "config_user"   # a person's layer: its own namespace, read by key; saving one never bumps the global version or flushes caches


def own_off(ul) -> set:
    """What a person's own layer turned off: feature keys and addons.<side>.<name> (an allow grant never turns those on)."""
    if not isinstance(ul, dict): return set()
    f, a = ul.get("features"), ul.get("addons")
    return ({k for k, v in f.items() if v is False} if isinstance(f, dict) else set()) | \
        ({f"addons.{s}.{n}" for s, x in a.items() if isinstance(x, dict) for n, v in x.items() if v is False} if isinstance(a, dict) else set())

def user_layer(db: Session, uid: str) -> dict | None:
    def read():
        r = db.get(M.KV, (USER_NS, uid)); return r.value if r else None
    if db.info.get("cfg_dirty") or db.new or db.dirty or db.deleted: return read()     # unflushed changes: read through this session
    from .reqcache import remember
    return remember(("kv", USER_NS, uid), read)
TOP_KEYS = {"wallet": dict, "entitlements": dict, "watermark": dict, "exports": dict, "downloads": dict, "studioTools": dict, "contentRules": dict, "remarks": dict, "designs": dict, "menus": dict, "motion": dict, "sections": dict, "buttons": dict, "navV2": dict, "modules": dict, "nav": dict, "screens": dict, "features": dict, "limits": dict, "fees": dict, "languages": dict, "banner": (dict, type(None)), "theme": dict, "moduleNames": dict, "rtc": dict, "defaults": dict, "access": dict, "security": dict, "privacy": dict, "safety": dict, "spam": dict, "addons": dict}
TOP_KEYS["appearance"] = dict  # APPEAR-2
TOP_KEYS["emojiKeyboard"] = dict
TOP_KEYS["areas"] = dict; BASE["areas"] = {}  # areas.py: whole parts of the app, closed or open (step 67)
TOP_KEYS["landingHelpAskSettings"] = dict

def deep_merge(a, b):
    """b over a. dicts merge recursively; nav lists merge by item key; other values replace."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items(): out[k] = deep_merge(a[k], v) if k in a else copy.deepcopy(v)
        return out
    if isinstance(a, list) and isinstance(b, list) and all(isinstance(x, dict) and "key" in x for x in a + b):
        idx = {x["key"]: dict(x) for x in a}
        for x in b: idx[x["key"]] = deep_merge(idx.get(x["key"], {}), x)
        return sorted(idx.values(), key=lambda x: x.get("order", 99))
    return copy.deepcopy(b)

def kv(db: Session, ns: str, key: str, default=None):
    r = db.get(M.KV, (ns, key)); return r.value if r else default

def layers(db: Session) -> dict: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "config"))}
def version(db: Session) -> int: return int((kv(db, "config_meta", "version") or {}).get("v", 1))
def zones(db: Session) -> dict: return kv(db, "appcfg", "zones") or DEFAULT_ZONES
def slabs(db: Session) -> list: return (kv(db, "appcfg", "slabs") or {}).get("items") or DEFAULT_SLABS
OLD_SEED_LANGS = ["en", "hi", "ta", "te", "kn", "ml", "mr", "bn"]  # what seed.py stored before #127
def languages(db: Session) -> dict:
    """Which languages are ON: one switch per language, every one OFF until an admin turns it on (owner, 13 Dec). English is always on.
    A list the seed stored (the first eight, or all 23) was never an admin's choice, so it counts as none; "chosen" marks a list an admin saved."""
    v = kv(db, "appcfg", "languages") or {}; av = v.get("available") or []
    if not v.get("chosen") and av in (OLD_SEED_LANGS, ALL_LANGS): av = []
    av = ["en", *[c for c in av if c != "en"]]; d = v.get("default", "en")
    return {"available": av, "default": d if d in av else "en"}

def language_on(db: Session, lang: str) -> bool:
    """May this language be shown to people now? Both the main switch (languagePacks) and the language's own switch must be on."""
    if (lang := (lang or "en").lower()) == "en": return True
    from .config import CONFIG_CACHE_TTL_SEC as ttl
    m = meta_cached(db, 0 if db.info.get("cfg_dirty") else ttl); return not english_only(m["layers"]) and lang in m["langs"]["available"]

ZONE_LEVELS = ("region", "zone", "city", "town", "local_area")

def is_regional(z: dict) -> bool:
    """A zone limited to part of a country. Being in the country alone never puts anyone in it."""
    return bool(z.get("states") or z.get("districts") or z.get("pins") or z.get("shapes"))

def zone_for(country: str, zs: dict, state: str = "", district: str = "", pin: str = "", point: tuple | None = None) -> str:
    """EM-11: the most specific zone wins — PIN, then district (STATE:slug or name), then state, then country, then "*".
    Before this only the country was used, so a zone's states never applied to config."""
    from .india_states import codes, hit   # Telangana TG/TS and Odisha OD/OR are one state (restacked 74188271)
    st, dist = (state or "").upper(), (district or "").lower()
    keys = {f"{c.lower()}:{dist.split(':', 1)[-1]}" for c in codes(st)}
    if point:      # a drawn map area (map_shapes) is the most specific match; only resolve() passes one, and only while features.mapZones is ON
        from .map_shapes import pick
        if (k := pick(zs, point[0], point[1])): return k
    if pin:
        for k, z in zs.items():
            if pin in (z.get("pins") or []): return k
    if dist:
        for k, z in zs.items():
            if any(dist in (d.lower(), d.lower().split(":", 1)[-1]) or d.lower() in keys for d in (z.get("districts") or [])): return k
    if st:
        for k, z in zs.items():
            cs = z.get("countries") or []
            if hit(st, z.get("states")) and (not cs or country in cs or "*" in cs): return k
    for k, z in zs.items():
        if country in z.get("countries", []) and not is_regional(z): return k
    for k, z in zs.items():
        if "*" in z.get("countries", []) and not is_regional(z): return k
    return "IN-ALL"

BASE["features"].setdefault("zoneParents", False)      # 27 Dec (zone_moves.py): the settings of the zones above count too
def parents_on(ls: dict) -> bool: return ((ls.get("base") or {}).get("features") or {}).get("zoneParents", BASE["features"]["zoneParents"]) is True
def parents(zs: dict, zone: str) -> list[str]:
    """The zones above this one, the nearest first. A loop (refused when saving) ends it."""
    out, k = [], (zs.get(zone) or {}).get("parent")
    while k and k in zs and k != zone and k not in out: out.append(k); k = zs[k].get("parent")
    return out
def _no_money(layer: dict) -> dict:
    """What a zone hands down. Never money: what somebody pays changes only with a price change a second person approved (vibeloop5, 27 Dec)."""
    from .feature_registry import META
    from .settings_guard import money_switches
    shut = {"payments", *MONEY_FLAGS, *money_switches(), *(k for k, m in META.items() if m[2] == "money")}; out = {k: v for k, v in layer.items() if k not in ("fees", "wallet", "entitlements", "addons")}
    if isinstance(out.get("features"), dict): out["features"] = {k: v for k, v in out["features"].items() if k not in shut and not k.startswith("pay_")}
    return out
def with_parents(ls: dict, zs: dict, zone: str) -> dict:
    """zoneParents (OFF): the zone's layer with the layers of the zones above it underneath. Its own settings win; money is never handed down. OFF, or nothing above has settings: the same layers."""
    if not parents_on(ls) or not (up := [f"zone:{k}" for k in reversed(parents(zs, zone)) if ls.get(f"zone:{k}")]): return ls
    mine: dict = {}
    for k in up: mine = deep_merge(mine, copy.deepcopy(_no_money(_expand(ls.get(k) or {}))))
    mine = deep_merge(mine, copy.deepcopy(_expand(ls.get(f"zone:{zone}") or {})))
    return {**ls, f"zone:{zone}": mine}

def slab_for(followers: int, ss: list) -> str:
    for s in ss:
        if followers >= s.get("minFollowers", 0) and ("maxFollowers" not in s or followers <= s["maxFollowers"]): return s["key"]
    return ss[0]["key"] if ss else "starter"

def active_campaign(camps: list, zone: str, now: int | None = None) -> dict | None:
    """EM-04-036 festival themes: the scheduled theme campaign live right now for this zone (first match in list order)."""
    import time
    now = now or int(time.time() * 1000)
    return next((c for c in camps or [] if c.get("enabled", True) and c["startAt"] <= now < c["endAt"] and (not c.get("zones") or zone in c["zones"])), None)

def scope_keys(ls: dict, country: str, zone: str, slab: str, lang: str, role: str = "", city: str = "", device: str = "", appver: str = "",
               plan: str = "", mode: str = "", acct: str = "", state: str = "", spec: bool = False) -> list[str]:
    """The layer keys that apply, in order (R67). spec (features.rulePrecedence, owner 20 Dec, OFF): the owner's order,
    global > country > state > city > zone > (slab, device, app version, plan, mode) > role > account, then the language words."""
    from .feature_registry import version_lt
    vers = sorted((k for k in ls if k.startswith("appver:") and appver and not version_lt(appver, k[7:])),
                  key=lambda k: [int(x) for x in k[7:].split(".")])
    S = lambda *ks: [k for k in ks if k]
    if spec:
        return S(f"country:{country}", f"state:{state}" if state else "", f"city:{city}" if city else "", f"zone:{zone}", f"slab:{slab}",
                 f"device:{device}" if device else "", *vers, f"plan:{plan}" if plan else "", f"mode:{mode}" if mode else "",
                 f"role:{role}" if role else "", f"acct:{acct}" if acct else "", f"lang:{lang}")
    return [k for k in (f"country:{country}", f"state:{state}" if state else "", f"zone:{zone}", f"slab:{slab}", f"role:{role}" if role else "", f"city:{city}" if city else "",
                        f"device:{device}" if device else "", *vers, f"plan:{plan}" if plan else "", f"acct:{acct}" if acct else "", f"mode:{mode}" if mode else "", f"lang:{lang}") if k]


def locked_paths() -> list[str]:
    """Security and legal settings no narrower layer may change (owner 20 Dec), while rulePrecedence is on: settings_guard's protected ones."""
    from .settings_guard import PROTECT, STAFF_SECURITY
    return sorted({*PROTECT, *(f"features.{k}" for k in STAFF_SECURITY)})


def _keep_global(cfg: dict, glob: dict):
    for path in locked_paths():
        src, dst, parts = glob, cfg, path.split(".")
        for p in parts[:-1]:
            src = src.get(p) if isinstance(src, dict) else None; dst = dst.setdefault(p, {}) if isinstance(dst, dict) else None
        if isinstance(src, dict) and isinstance(dst, dict):
            if parts[-1] in src: dst[parts[-1]] = copy.deepcopy(src[parts[-1]])
            else: dst.pop(parts[-1], None)


def resolve_with(ls: dict, country: str, zone: str, slab: str, lang: str, ver: int = 1, langs: dict | None = None, campaign: dict | None = None,
                 role: str = "", city: str = "", device: str = "", appver: str = "", plan: str = "", mode: str = "", acct: str = "", state: str = "",
                 spec: bool = False) -> dict:
    cfg = deep_merge(copy.deepcopy(BASE), copy.deepcopy(_expand(ls.get("base") or {})))  # never mutate the shared BASE
    glob = copy.deepcopy(cfg) if spec else None
    for key in scope_keys(ls, country, zone, slab, lang, role, city, device, appver, plan, mode, acct, state, spec):
        if key in ls and not (key.startswith("lang:") and "theme" in ls[key]):
            layer = _expand(ls[key])
            if key.startswith("plan:"):      # L1469: whatever a plan layer holds (old, approved), it never takes privacy, safety or recovery away
                from .settings_guard import strip_paywall
                layer = strip_paywall(layer)
            cfg = deep_merge(cfg, layer)
    if spec: _keep_global(cfg, glob)
    if campaign:  # a live festival theme sits on top of the layers until its end time, then the normal theme returns
        cfg["theme"] = deep_merge(cfg["theme"], expand_theme_layer(campaign["theme"])); cfg["themeCampaign"] = {"key": campaign["key"], "name": campaign.get("name"), "endAt": campaign["endAt"]}
    if ds := _DES.resolve(cfg.pop("designs", None), expand_theme_layer(campaign["theme"]) if campaign else None, deep_merge, check_contrast): cfg["theme"]["designs"] = ds
    cfg["theme"]["hash"] = theme_hash(cfg["theme"])
    cfg["sections"] = _sections.clean(cfg.get("sections"))
    cfg["buttons"] = _buttons.clean(cfg.get("buttons"))
    if langs: cfg["languages"] = {**cfg["languages"], "available": langs.get("available", cfg["languages"]["available"]), "default": langs.get("default", "en")}
    for key in (f"country:{country}", f"zone:{zone}"):      # C/13: a country or zone may offer fewer of them, never more, and always the default one
        few = ((ls.get(key) or {}).get("languages") or {}).get("available")
        if few and isinstance(few, list): cfg["languages"]["available"] = [c for c in cfg["languages"]["available"] if c in few or c == cfg["languages"]["default"]]
    strings = cfg["languages"].setdefault("strings", {})
    lang_strings = ((ls.get(f"lang:{lang}") or {}).get("languages") or {}).get("strings") or {}
    from . import i18n_packs as _packs  # code-shipped packs are the floor; the DB lang layer (admin) wins
    for k, v in _packs.pack(lang)["strings"].items():
        if k not in lang_strings: strings[k] = v
    if (cfg.get("features") or {}).get("langDrafts") is True:      # R84: machine drafts of the most-seen app strings, only while the admin has them on (native review first)
        for k, v in (_packs.pack(lang).get("draft") or {}).items():
            if k not in lang_strings and k not in strings: strings[k] = v
    if "meta" not in cfg["languages"]:  # vibeloop3's ADMIN-1 may set it; otherwise computed from packs + this lang's DB strings
        cfg["languages"]["meta"] = {c: _packs.meta_for(c, lang_strings if c == lang else ((ls.get(f"lang:{c}") or {}).get("languages") or {}).get("strings"))
                                    for c in cfg["languages"].get("available", [])}
    for m, name in (cfg.get("moduleNames") or {}).items():  # admin-renamed modules, unless the lang layer overrides
        for k in (f"module.{m}", f"module.{m.capitalize()}"):
            if k not in lang_strings and f"module.{m}" not in lang_strings: strings[k] = name
    # Both tab sets are resolved here; nav_tabs() picks one at the very end, once schedules, holds and rollouts have spoken.
    cfg[NAV_V2_KEY] = {m: deep_merge(copy.deepcopy(NAV_V2[m]), cfg.get("navV2", {}).get(m, [])) for m in ("social", "chat")}
    cfg.pop("navV2", None)
    for mod in [*cfg["nav"].values(), *cfg[NAV_V2_KEY].values()]:
        for it in mod: it["label"] = strings.get(f"nav.{it['key']}", it["label"])
    for lst in MENU_LISTS:  # translated menu labels: languages.strings "menu.<list>.<key>"
        for it in (cfg.get("menus") or {}).get(lst, []): it["label"] = strings.get(f"menu.{lst}.{it['key']}", it["label"])
    return {"version": ver, "resolvedFor": {"country": country, "zone": zone, "slab": slab, "lang": lang, **({"role": role} if role else {}),
                                           **({"city": city} if city else {}), **({"device": device} if device else {}), **({"appVersion": appver} if appver else {}),
                                           **({"plan": plan} if plan else {}), **({"mode": mode} if mode else {})}, **cfg}

NAV_V2_KEY = "_navV2"  # internal: never leaves resolve()

def nav_tabs(cfg: dict) -> dict:
    """The V2 tabs follow the FINAL value of features.navV2 (layers, then schedules, then holds / modes / rollouts / dependencies), so the
    switch and the tabs can never disagree. Shallow copy only: the cached config is never changed."""
    out = {k: v for k, v in cfg.items() if k != NAV_V2_KEY}
    if cfg["features"].get("navV2"): out["nav"] = cfg[NAV_V2_KEY]; out["navAlias"] = NAV_V2_ALIAS
    return out

def followers(db: Session, uid: str) -> int:
    from .reqcache import remember
    if db.info.get("cfg_dirty") or db.new or db.dirty or db.deleted: return _followers(db, uid)
    return remember(("followers", uid), lambda: _followers(db, uid))

def _followers(db: Session, uid: str) -> int:
    from .follower_counts import count; return count(db, uid)      # a big number is kept for a minute

META_KEY = "cfg:meta"
META_KEYS = ("layers", "zones", "slabs", "langs", "ver", "camps", "schedules", "planned", "rollouts", "holds", "modes", "rules", "userToggles", "where", "fest", "careRead")      # every key _meta builds: a cached meta missing one is a miss (a partial write)
GEN_KEY = "cfg:gen"      # one shared counter (Redis INCR), raised after every committed config change: one clock for every host


def meta_cached(db: Session, ttl: float) -> dict:
    """The config inputs, cached for ttl. Closes the last race of invalidate(): a request in another process that read the OLD rows
    just before a commit could put them back after the after-commit delete, and they would be served for up to ttl. Each cached meta
    carries the generation read BEFORE its database read; only a meta of the current generation is served (bg vibeloop4; vibeloop1
    8 Dec: one counter in Redis, not host clocks, so clock skew can't serve stale or refuse fresh)."""
    from .cache import cache
    if ttl <= 0: return _meta(db)
    gen = cache.peek(GEN_KEY) or 0
    m = cache.shared(META_KEY)      # read only: nobody below changes it
    if isinstance(m, dict) and m.get("_gen") == gen and all(k in m for k in META_KEYS): return m
    m = _meta(db); m["_gen"] = gen
    cache.put(META_KEY, m, ttl)
    return json.loads(json.dumps(m))


def _fest(db: Session) -> dict:
    from .festival_looks import pack      # what staff set about festivals and the days they confirmed; empty until they do
    return pack(db)


def _care_read(db: Session) -> dict:
    from .raji_care import all_read      # the care texts a native reader said yes to: the app compares the marks with its own list (lib/rajiCare)
    return {k: v["mark"] for k, v in all_read(db).items()}


def _meta(db: Session) -> dict:
    ver = version(db)      # FIRST: read last, a save between the two gave the OLD layers the NEW number, and resolve() kept that answer under it for the whole TTL (virtual testers, 16 Dec)
    return {"layers": layers(db), "zones": zones(db), "slabs": slabs(db), "langs": languages(db), "ver": ver,
            "camps": (kv(db, "appcfg", "themeCampaigns") or {}).get("items", []),
            "schedules": (kv(db, "appcfg", "featureSchedules") or {}).get("items", []), "planned": (kv(db, "appcfg", "plannedWork") or {}).get("items", []),
            "rollouts": kv(db, "appcfg", "featureRollouts") or {}, "holds": kv(db, "appcfg", "featureHolds") or {}, "modes": kv(db, "appcfg", "featureModes") or {}, "rules": kv(db, "appcfg", "featureRules") or {},
            "userToggles": kv(db, "appcfg", "featureUserToggle") or {},
            "fest": _fest(db), "careRead": _care_read(db), "where": kv(db, "featureWhere", "all") or {}}      # R185 location rules and the emergency switch: read with the rest, so a warm resolve asks the database nothing

def invalidate(db: Session | None = None):
    """Drop the cached config inputs. Called by every config write (routes_config.bump). With a session, the session is marked
    so it bypasses the cache for the rest of its transaction, and the key is dropped again after commit (closes the race where
    another request re-caches pre-commit data). Without Redis, other processes may serve the old config for ≤ CONFIG_CACHE_TTL_SEC."""
    from .cache import cache
    cache.delete(META_KEY)
    if db is None: cache.incr(GEN_KEY)      # no transaction to wait for
    if db is not None and not db.info.get("cfg_dirty"):
        from sqlalchemy import event
        db.info["cfg_dirty"] = True
        def _after(sess): sess.info.pop("cfg_dirty", None); cache.incr(GEN_KEY); cache.delete(META_KEY)
        event.listen(db, "after_commit", _after, once=True)
        event.listen(db, "after_rollback", lambda sess: sess.info.pop("cfg_dirty", None), once=True)

def english_only(ls: dict) -> bool:
    """R100 (owner, 2 Dec): English only until an admin turns features.languagePacks on in the base layer (after a native-speaker review)."""
    return (_expand((ls or {}).get("base") or {}).get("features") or {}).get("languagePacks") is not True


def english_only_now(db: Session) -> bool:
    from .config import CONFIG_CACHE_TTL_SEC as ttl
    return english_only(meta_cached(db, 0 if db.info.get("cfg_dirty") else ttl)["layers"])


SAFETY_EXTRAS = ("safeArrival", "checkInCircle", "emergencyCard", "silentCheck")      # these stay with Hush off


def addons_follow(cfg: dict) -> dict:
    """Hush off closes every Hush extra, Glow off every Glow extra: in the app's lists and on the server. Numbers (limits) and safety extras stay."""
    a = cfg.get("addons"); m = cfg.get("modules") or {}
    off = [s for s, k in (("hush", "chat"), ("glow", "social")) if m.get(k) is not True and isinstance((a or {}).get(s), dict)]
    return cfg if not off else {**cfg, "addons": {**a, **{s: {k: False if v is True and k not in SAFETY_EXTRAS else v for k, v in a[s].items()} for s in off}}}


def own_copy(v):
    """A copy that shares nothing. marshal knows plain values only and is several times quicker than deepcopy; anything else goes the slow way."""
    try: return marshal.loads(marshal.dumps(v))
    except ValueError: return copy.deepcopy(v)


def resolve(db: Session, user: M.User | None = None, country: str | None = None, lang: str | None = None, slab: str | None = None, narrow: bool = True,
            client: dict | None = None, zone: str | None = None) -> dict:
    """The viewer's config, the caller's own copy."""
    return own_copy(_resolve(db, user, country, lang, slab, narrow, client, zone))


def features_of(db: Session, user: M.User | None = None, client: dict | None = None) -> dict:
    """Only the switches: the same rules as resolve(), asked again each time, without copying words, themes and menus nobody asked for."""
    return dict(_resolve(db, user, client=client)["features"])


def _resolve(db: Session, user: M.User | None = None, country: str | None = None, lang: str | None = None, slab: str | None = None, narrow: bool = True,
             client: dict | None = None, zone: str | None = None) -> dict:
    """resolve() without the copy: read it, never change it. The gates and the route of ONE request ask the same question up to six times: the answer
    is kept for that request only, and forgotten at any write (reqcache). Unsaved changes are never answered from it."""
    from .reqcache import memo
    m = memo()
    if db.info.get("cfg_dirty") or db.new or db.dirty or db.deleted: return _resolve_now(db, user, country, lang, slab, narrow, client, zone)
    from .feature_registry import CLIENT
    # country is not part of the key: _resolve_now answers every viewer as COUNTRY (India only), so "IN" and None were the same question asked twice
    from . import first_release as _fr      # the release kill switches (env) are part of the answer, so part of the key
    k = ("resolved", user.id if user else None, lang, slab, narrow, zone, (_fr.on(), _fr.no_ads(), _fr.no_payments(), _fr.no_health(), _fr.no_lifereel()), *(json.dumps(c, sort_keys=True, default=str) for c in (client, CLIENT.get())))
    if m is not None and k in m: return m[k]
    out = _person_cached(db, user, k, lambda: _resolve_now(db, user, country, lang, slab, narrow, client, zone))
    if m is not None: m[k] = out
    return out



# One person's resolved config, kept in this process for at most PERSON_TTL seconds (owner 21 Dec, speed; vibeloop1's yes 22 Dec).
# A change is seen at once, never after the TTL: the key holds the config version, the person's own layer and row, and WRITE_GEN, a shared
# counter raised after EVERY committed database write (rules, grants, regions, switches, ads, tax... anything), so no input can change unseen.
# Only time-driven inputs (schedules, campaigns) may lag, by <= PERSON_TTL. Never shared across people (the id is in the key).
# Off when CONFIG_CACHE_TTL_SEC is 0. Without Redis, another API process sees a write within PERSON_TTL (as the config cache already does).
_ROW_KEYS = ("id", "role", "state", "city", "country", "profile", "settings", "verified", "suspended", "created_at", "phone_verified", "email_verified", "mfa_required")
PERSON_TTL, _PERSON, _PERSON_MAX, WRITE_GEN = 5, {}, 2000, "cfg:wgen"
_PERSON_LOCK = threading.Lock()

def _person_cached(db: Session, user, k: tuple, compute):
    from .config import CONFIG_CACHE_TTL_SEC
    from .cache import cache
    ttl = min(PERSON_TTL, CONFIG_CACHE_TTL_SEC)
    if ttl <= 0: return compute()
    import time
    row = json.dumps([getattr(user, k, None) for k in _ROW_KEYS], sort_keys=True, default=str)   # the caller's own row, only what the rules read (no name, phone, email) if user else ""
    from .feature_center import group_rules
    from .people_groups import any_of
    keys = sorted({g["k"] for g in group_rules(db)}) if user else []      # who is in a group comes from its owner's own answer, not always a row of ours: asked each time, so who left is out at once (test_people_groups)
    full = (*k, cache.peek(WRITE_GEN), meta_cached(db, CONFIG_CACHE_TTL_SEC)["ver"], json.dumps(user_layer(db, user.id) if user else None, sort_keys=True, default=str), row, tuple(sorted(any_of(db, user.id, keys))) if keys else ())
    now = time.monotonic(); hit = _PERSON.get(full)
    if hit and hit[0] > now: return hit[1]
    at = cache.cleared; out = compute()
    if at != cache.cleared: return out      # everything was cleared meanwhile: this answer may still be the old one
    with _PERSON_LOCK:      # the oldest first: what is past its seconds goes. It used to stay until 20,000 were kept, 60 KB each: over 1 GB in every server process (26 Dec)
        while _PERSON and (len(_PERSON) >= _PERSON_MAX or next(iter(_PERSON.values()))[0] <= now): _PERSON.pop(next(iter(_PERSON)))
        _PERSON.pop(full, None); _PERSON[full] = (now + ttl, out)
    return out

# "Was here a moment ago" is written once a minute for everybody who has the app open, and no rule reads it: it must not make the kept answers of all the
# others be worked out again (load run, 26 Dec: with a few people in the app nothing was ever found kept). Everything else counts, as said above.
_HERE = {"users": {"last_seen_at"}, "auth_sessions": {"last_seen"}}

def _only_here(x) -> bool:
    changed = set(_sa_inspect(x).committed_state); return bool(changed) and changed <= _HERE.get(x.__tablename__, set())

def _wrote(sess, ctx, inst=None):
    if sess.new or sess.deleted or any(not _only_here(x) for x in sess.dirty): sess.info["wgen"] = True

def _committed(sess):
    if sess.info.pop("wgen", None):
        from .cache import cache
        cache.incr(WRITE_GEN)

from sqlalchemy import event as _ev, inspect as _sa_inspect
from sqlalchemy.orm import Session as _S
def _dml(st):      # writes that skip the unit of work (insert().on_conflict..., update(), delete() through db.execute)
    if (st.is_insert or st.is_update or st.is_delete) and getattr(getattr(st.statement, "table", None), "name", "") != "active_days": st.session.info["wgen"] = True      # active_days: the same "was here", once a day

_ev.listen(_S, "before_flush", _wrote); _ev.listen(_S, "do_orm_execute", _dml); _ev.listen(_S, "after_commit", _committed)
_ev.listen(_S, "after_rollback", lambda sess: sess.info.pop("wgen", None))


def _resolve_now(db: Session, user: M.User | None = None, country: str | None = None, lang: str | None = None, slab: str | None = None, narrow: bool = True,
                 client: dict | None = None, zone: str | None = None) -> dict:
    """Layered config for one viewer (zone: only the admin preview says one). Inputs (KV rows) and outputs are cached for CONFIG_CACHE_TTL_SEC (app.cache); config
    writes invalidate. Output depends only on (version, country, zone, slab, lang), so many users share one cache entry."""
    from .cache import cache
    from .config import CONFIG_CACHE_TTL_SEC as ttl
    if db.info.get("cfg_dirty"): ttl = 0  # this transaction changed config: never cache/serve uncommitted state
    m = meta_cached(db, ttl)
    p = (user.profile or {}) if user else {}
    country = COUNTRY  # India-only: every viewer resolves as IN (no foreign country layers)
    lang = (lang or p.get("lang") or m["langs"].get("default", "en")).lower()[:3]
    eng = english_only(m["layers"])
    if eng or lang not in m["langs"]["available"]: lang = "en"      # R100: no other language's strings while languagePacks or that language's own switch is OFF, whatever the profile says
    slab = slab or slab_for(followers(db, user.id) if user else 0, m["slabs"])
    point = None
    if user and zone not in m["zones"] and p.get("pin"):
        from . import map_shapes as _MS
        if _MS.is_on(m["layers"]) and _MS.any_shapes(m["zones"]): point = _MS.pin_point(db, str(p["pin"]))
    zone = zone if zone in m["zones"] else zone_for(country, m["zones"], (user.state if user else "") or "", str(p.get("district") or ""), str(p.get("pin") or ""), point)
    camp = active_campaign(m.get("camps") or [], zone)
    ls = with_parents(m["layers"], m["zones"], zone); c = client or {}
    plat = c.get("platform") if c.get("platform") in ("android", "ios", "web") else ""          # bounded: never a raw client string in a cache key
    cver = c.get("version") if isinstance(c.get("version"), str) and APPVER_RE.match(c["version"]) else ""
    role = (getattr(user, "role", "") or "") if user and any(k.startswith("role:") for k in ls) else ""
    city = ((getattr(user, "city", "") or "").strip().lower().replace(" ", "-")[:40]) if user and any(k.startswith("city:") for k in ls) else ""
    state = ((getattr(user, "state", "") or "").strip().lower().replace(" ", "-")[:40]) if user and any(k.startswith("state:") for k in ls) else ""
    spec = (_expand(ls.get("base") or {}).get("features") or {}).get("rulePrecedence", BASE["features"].get("rulePrecedence")) is True
    device = plat if plat and any(k.startswith("device:") for k in ls) else ""
    appver = cver if cver and any(k.startswith("appver:") for k in ls) else ""
    plan = plan_of(db, user) if user and any(k.startswith("plan:") for k in ls) else ""          # only when an admin made a plan layer: no cost otherwise
    mode = c.get("mode") if c.get("mode") in ("hush", "glow") and any(k.startswith("mode:") for k in ls) else ""
    acct = ""
    if user and any(k.startswith("acct:") for k in ls):
        from .routes_account_mode import account_mode
        acct = account_mode(db, user)
    made = lambda camp: cache.shared_or_set(f"cfg:{m['ver']}:{country}:{zone}:{slab}:{lang}:{camp['key'] if camp else '-'}:{role}:{city}:{device}:{appver}:{plan}:{mode}:{acct}:{state}:{int(spec)}", ttl,
                           lambda: resolve_with(ls, country, zone, slab, lang, m["ver"], {"available": ["en"], "default": "en"} if eng else m["langs"], camp, role, city, device, appver, plan, mode, acct, state, spec))
    cfg = made(camp)
    ul = user_layer(db, user.id) if user else None
    if ul: cfg = user_overlay(cfg, ul)
    off = own_off(ul)
    from .feature_schedule import apply as _sched  # EM-02-031: time-boxed feature switches (overlay, never cached)
    cfg = _sched(cfg, m.get("schedules") or [], zone)
    modes = m.get("modes") or {}
    if m.get("planned"):      # planned maintenance with a start and an end (plannedWork, OFF)
        from .planned_work import apply as _planned
        cfg, modes = _planned(cfg, m["planned"], modes, zone)
    # after the schedules, so a hold, rollout or protected key wins over a schedule that turns something on (deny wins)
    from .screen_rules import keep as _keep_screens   # R160: account, safety and law screens stay reachable
    from .feature_registry import only_true   # a section or a screen whose value nobody can read is OFF
    cfg = {**cfg, "modules": only_true(cfg.get("modules"), BASE["modules"]), "screens": _keep_screens(only_true(cfg.get("screens"), BASE["screens"]))}
    from .areas import close_pages
    cfg = close_pages(cfg)
    cfg = addons_follow(cfg)      # extras follow their side
    from .first_release import overlay
    if not narrow: return nav_tabs(overlay(cfg))
    from .feature_center import narrow as _rules      # R152: who may use what; before the registry, so that what depends on a closed feature closes too
    cfg = _rules(db, cfg, m.get("rules"), user, client, off, m.get("userToggles"))   # AD6: an allow grant may turn a feature ON for one person (lifts)
    cfg = addons_follow(cfg)      # again: a grant for one person (the line above) never opens an extra of a side that is off
    from . import feature_registry as FR  # §04: protected keys, holds, dependencies, per-user rollout cohorts (deny wins)
    rolls = m.get("rollouts") or {}
    feats, _ = FR.apply(cfg["features"], rolls, m.get("holds") or {}, user.id if user else None,
                        modes, cfg.get("modules") or {}, client, FR.where_for(db, user, rolls, m.get("where")))
    if feats.get("festivalLooks") is True:      # today's festival and tomorrow's, beside the theme: its hash stays, so no app starts again
        from .festival_looks import for_config
        cfg = {**cfg, "festival": for_config(db, m["fest"], user, camp, lambda k: feats.get(k) is True)}
        if camp and not ((cfg["festival"]["now"] or {}).get("hand")): cfg = {**{k: x for k, x in cfg.items() if k != "themeCampaign"}, "theme": made(None)["theme"]}      # a quiet day, or the person's own choice: the theme made by hand is not worn either
    if m.get("careRead"): cfg = {**cfg, "careRead": m["careRead"]}
    cfg = _AP.for_person(overlay({**cfg, "features": feats}))     # R190: Skyline and its glass mode only for people who have it
    from .feature_center import switchable   # R44/AD7: what people may switch off for themselves: the rules' userOff (and the old store, read as it)
    return nav_tabs(_REM.served({**cfg, "featureModes": FR.modes_out(modes, cfg["features"]),
                                 "userToggles": switchable(m.get("rules"), m.get("userToggles"))}))

PLAN_TTL = 60   # seconds a person's plan is cached (a new or ended subscription shows within a minute; forget_plan() clears it at once)


def plan_of(db: Session, user) -> str:
    """The person's active subscription plan id ('' = none), from the shared cache: no query per request."""
    from .cache import cache
    def look():
        return db.scalar(select(M.Subscription.plan_id).where(M.Subscription.user_id == user.id, M.Subscription.status == "active",
                                                               M.Subscription.renews_at > M.now_ms()).order_by(M.Subscription.at.desc()).limit(1)) or ""
    v = cache.get_or_set(f"plan:{user.id}", PLAN_TTL, lambda: {"p": look()})
    p = (v or {}).get("p") or ""
    return p if re.match(r"^[a-z0-9_-]{1,40}$", p) else ""


def forget_plan(uid: str) -> None:
    from .cache import cache
    cache.delete(f"plan:{uid}")


def _plan_changes(db, ctx) -> None:
    """Any subscription written anywhere (paid, trial, cancelled, expired, refunded): that person's cached plan goes at once."""
    for x in (*db.new, *db.dirty, *db.deleted):
        if isinstance(x, M.Subscription) and x.user_id:
            db.info.setdefault("vl_plan_forget", set()).add(x.user_id)
            try: forget_plan(x.user_id)
            except Exception: pass     # the cache is never a reason to fail a payment; the TTL ends it anyway


def _plan_committed(db) -> None:
    """Again after COMMIT (vibeloop5 LOW-1): a request that re-cached the old plan between the flush and the commit is cleared too."""
    for uid in db.info.pop("vl_plan_forget", set()):
        try: forget_plan(uid)
        except Exception: pass


from sqlalchemy import event as _sa_event
from sqlalchemy.orm import Session as _SASession
_sa_event.listen(_SASession, "after_flush", _plan_changes)
_sa_event.listen(_SASession, "after_commit", _plan_committed)
_sa_event.listen(_SASession, "after_rollback", lambda db: db.info.pop("vl_plan_forget", None))


def validate_layer(key: str, override, existing: dict) -> str | None:
    """Return an error message, or None if the layer is valid."""
    if not LAYER_RE.match(key): return "Layer key must be base | country:IN (India-only) | zone:KEY | slab:key | lang:code | role:name | state:name | city:name | device:android|ios|web | appver:1.2.3 | plan:id | acct:general|professional|organisation | mode:hush|glow | user:id"
    if not isinstance(override, dict): return "Layer must be a JSON object"
    if key.startswith("user:") and (set(override) - {"features", "modules", "screens", "defaults"} or override.get("defaults", NO_MOODS) != NO_MOODS): return "A person's layer may only turn features, modules or screens off"
    for k, v in override.items():
        if k not in TOP_KEYS: return f"Unknown config key: {k}"
        if not isinstance(v, TOP_KEYS[k]): return f"{k} has the wrong type"
    if isinstance(bn := override.get("banner"), dict) and (l := bn.get("link")) and l != (((existing or {}).get(key) or {}).get("banner") or {}).get("link"):      # an older one stops no other change
        from .safe_links import problem
        if p := problem(l if isinstance(l, str) else "x"): return f"banner.link: {p}"
    if key.startswith("lang:"):
        if "theme" in override: return "A language layer may not change the theme"
        if "moduleNames" in override: return "A language layer renames modules via languages.strings module.social / module.chat"
        if set(override) - {"languages", "nav"} or set(override.get("languages", {})) - {"strings"}: return "A language layer may only change languages.strings and labels"
        for mod in override.get("nav", {}).values():
            if not isinstance(mod, list) or any(set(i) - {"key", "label"} for i in mod): return "A language layer may only change nav labels"
    if "rtc" in override:
        ice = override["rtc"].get("iceServers")
        if set(override["rtc"]) - {"iceServers"} or not isinstance(ice, list) or len(ice) > 5: return "rtc has iceServers (≤5) only"
        for s in ice:
            if not isinstance(s, dict) or set(s) != {"urls"} or not isinstance(s["urls"], list) or not all(isinstance(x, str) and x.startswith("stun:") and len(x) < 200 for x in s["urls"]):
                return "rtc.iceServers in config are public STUN only: [{urls: [\"stun:host:port\"]}] — put TURN in Plugs → turn"
    if "motion" in override:
        from .motion_cfg import validate as _mv
        if (err := _mv(override["motion"])): return err
    if err := _DES.validate(override.get("designs")): return err
    if err := _REM.validate(key, override, BASE["screens"], BASE["features"]): return err
    if err := _SAF.validate(override): return err
    from .screen_rules import validate as _scr
    if err := _scr(override): return err
    from .areas import validate as _areas
    if err := _areas(override, ((existing or {}).get("base") or {}).get("areas") if key != "base" else None): return err
    if err := _STJ.validate(override): return err
    if err := _ENT.validate(override): return err
    wv = override.get("wallet")
    if wv is not None and (not isinstance(wv, dict) or set(wv) - {"eligible"} or not isinstance(wv.get("eligible", []), list) or any(not isinstance(x, str) or len(x) > 40 for x in wv.get("eligible", []))):
        return "wallet has eligible (a list of price-book categories)"
    if err := validate_menus(override.get("menus")): return err
    if err := _sections.validate(override.get("sections")): return err
    if err := _buttons.validate(override.get("buttons")): return err
    if err := _UA.validate(override): return err
    if key.startswith("lang:") and "appearance" in override: return "A language layer may not change appearance"
    if err := _AP.validate(override): return err
    mn = override.get("moduleNames", {})
    if set(mn) - {"social", "chat"}: return "moduleNames has social and chat only"
    for v in mn.values():
        if not isinstance(v, str) or not 1 <= len(v.strip()) <= 16 or v != v.strip(): return "Module names are 1–16 characters (trimmed)"
        if not any(ch.isalnum() for ch in v): return "Module names need at least one letter or number"
    for k in ("modules", "screens", "features"):
        if any(not isinstance(v, bool) for v in override.get(k, {}).values()): return f"{k} values must be true/false"
    for mod, items in [*override.get("nav", {}).items(), *override.get("navV2", {}).items()]:
        if mod not in ("social", "chat") or not isinstance(items, list): return "nav has social and chat lists only"
        if items is not override.get("nav", {}).get(mod) and any(isinstance(i, dict) and i.get("key") not in {x["key"] for x in NAV_V2[mod]} for i in items): return f"navV2.{mod} keys: {', '.join(x['key'] for x in NAV_V2[mod])}"
        for i in items:
            if not isinstance(i, dict) or not isinstance(i.get("key"), str): return "Each nav item needs a key"
            if "label" in i and (not isinstance(i["label"], str) or not 1 <= len(i["label"]) <= 30): return "Nav labels are 1–30 characters"
    few = override.get("languages", {}).get("available")
    was = ((existing.get(key) or {}).get("languages") or {}).get("available")      # one saved earlier never blocks other changes to the layer
    if few is not None and few != was and (not isinstance(few, list) or any(c not in ALL_LANGS for c in few)): return "languages.available must be a list of known language codes"
    strings = override.get("languages", {}).get("strings", {})
    if not isinstance(strings, dict) or any(not isinstance(v, str) or len(v) > 400 or len(k) > 120 for k, v in strings.items()): return "strings must map keys to text (≤400 chars)"
    for k in ("module.social", "module.chat"):
        if k in strings and (not 1 <= len(strings[k].strip()) <= 16 or not any(ch.isalnum() for ch in strings[k])): return "Module names are 1–16 characters with a letter or number"
    # Every combination this layer can take part in must keep ≥1 nav item per enabled module. Check it over base (+ the layer).
    ls = {**existing, key: override}
    combos = [("base",)] + [("base", k) for k in ls if k != "base"]
    for combo in combos:
        cfg = deep_merge(copy.deepcopy(BASE), copy.deepcopy(_expand(ls.get("base") or {})))  # never mutate the shared BASE
        for k in combo[1:]: cfg = deep_merge(cfg, _expand(ls[k]))
        for mod, on in cfg["modules"].items():
            if on and not any(i.get("enabled", True) for i in cfg["nav"].get(mod, [])):
                return f"At least one {mod} nav item must stay enabled while the {mod} module is on"
            if on and not any(i.get("enabled", True) for i in deep_merge(copy.deepcopy(NAV_V2[mod]), cfg.get("navV2", {}).get(mod, []))):
                return f"At least one {mod} V2 nav item must stay enabled while the {mod} module is on"
        if not any(i.get("route") == "SettingsHub" and i.get("enabled", True) for i in (cfg.get("menus") or {}).get("profile", [])):
            return "menus.profile must keep an enabled Control Room (SettingsHub) item, so nobody is locked out of their settings"
    return None

BACK_HOME = ("exit", "confirm", "firstTab")  # EM-05-016: Android back on a module's home screen
BACK_HUSH = ("stay", "glow")                  # back on the Hush home: leave the app as usual, or switch to Glow first

def validate_back(b) -> str | None:
    if b is None: return None
    if not isinstance(b, dict) or set(b) - {"home", "hush"}: return "menus.back has home and hush"
    if "home" in b and b["home"] not in BACK_HOME: return f"menus.back.home is one of {', '.join(BACK_HOME)}"
    if "hush" in b and b["hush"] not in BACK_HUSH: return f"menus.back.hush is one of {', '.join(BACK_HUSH)}"
    return None

ROUTE_RE = re.compile(r"^[A-Z][A-Za-z0-9]{1,40}$")
def validate_me_sections(v) -> str | None:
    """vlq #374: Me page section cards for Glow (social) and Hush (chat): ≤ 12 sections, ≤ 12 rows each, in-app routes only."""
    if v is None: return None
    if not isinstance(v, list) or len(v) > 12: return "menus.meSections: a list of up to 12 sections"
    for sec in v:
        if not isinstance(sec, dict) or set(sec) - {"key", "label", "icon", "module", "rows", "enabled", "order"}: return "menus.meSections: each section has key, label, icon, module, rows, enabled, order"
        if not re.match(r"^[a-z0-9_-]{1,30}$", str(sec.get("key", ""))): return "menus.meSections: section key a-z 0-9 _ -"
        if sec.get("module") not in ("social", "chat"): return f"menus.meSections.{sec['key']}: module is social or chat"
        if not isinstance(sec.get("label"), str) or not 1 <= len(sec["label"].strip()) <= 30: return f"menus.meSections.{sec['key']}: label 1–30"
        rows = sec.get("rows")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 12: return f"menus.meSections.{sec['key']}: 1–12 rows"
        for r in rows:
            if not isinstance(r, dict) or set(r) - {"route", "label", "sub", "icon", "needs"} or not ROUTE_RE.match(str(r.get("route", ""))): return f"menus.meSections.{sec['key']}: rows need an in-app route (e.g. SaveStack)"
            if not isinstance(r.get("label"), str) or not 1 <= len(r["label"]) <= 30: return f"menus.meSections.{sec['key']}: row label 1–30"
    return None

def validate_menus(m) -> str | None:
    """EM-05-017/018/019: menus can be reordered, renamed, hidden and pointed elsewhere, but only at in-app routes or https
    links on allowed domains; labels 1–30; ≤ 12 items per menu; Settings stays reachable from the profile menu."""
    if m is None: return None
    if set(m) - set(MENU_LISTS) - {"floating", "allowedDomains", "back", "meSections"}: return f"menus has {', '.join(MENU_LISTS)}, floating, allowedDomains, back, meSections"
    if err := validate_me_sections(m.get("meSections")): return err
    if err := validate_back(m.get("back")): return err
    doms = m.get("allowedDomains", [])
    if not isinstance(doms, list) or len(doms) > 30 or any(not isinstance(d, str) or not re.match(r"^([a-z0-9-]+\.)+[a-z]{2,}$", d) for d in doms):
        return "menus.allowedDomains: up to 30 domain names like example.org"
    for lst in MENU_LISTS:
        items = m.get(lst)
        if items is None: continue
        if not isinstance(items, list) or len(items) > 12: return f"menus.{lst}: a list of up to 12 items"
        for i in items:
            if not isinstance(i, dict) or not isinstance(i.get("key"), str) or not re.match(r"^[a-z0-9_-]{1,30}$", i["key"]): return f"menus.{lst}: each item needs a key (a-z, 0-9, _ -)"
            if set(i) - {"key", "label", "icon", "route", "url", "action", "enabled", "order", "module"}: return f"menus.{lst}.{i['key']}: unknown field"
            if "action" in i and i["action"] not in MENU_ACTIONS: return f"menus.{lst}.{i['key']}: action is one of {', '.join(MENU_ACTIONS)}"
            if "label" in i and (not isinstance(i["label"], str) or not 1 <= len(i["label"].strip()) <= 30): return f"menus.{lst}.{i['key']}: labels are 1–30 characters"
            if "route" in i and not (isinstance(i["route"], str) and ROUTE_RE.match(i["route"])): return f"menus.{lst}.{i['key']}: route is an app screen name like Settings"
            if "url" in i:
                u = i["url"]; host = re.match(r"^https://([^/:?#]+)", u or "") if isinstance(u, str) else None
                if not host or len(u) > 300: return f"menus.{lst}.{i['key']}: links must be https://"
                if host.group(1).lower() not in [*doms, *[x for x in (m.get("allowedDomains") or [])]]: return f"menus.{lst}.{i['key']}: {host.group(1)} isn't in menus.allowedDomains"
            if "module" in i and i["module"] not in ("social", "chat", "both"): return f"menus.{lst}.{i['key']}: module is social, chat or both"
            if "enabled" in i and not isinstance(i["enabled"], bool): return f"menus.{lst}.{i['key']}: enabled is true/false"
    f = m.get("floating")
    if f is not None:
        if not isinstance(f, dict) or set(f) - {"enabled", "label", "icon", "route"}: return "menus.floating: enabled, label, icon, route"
        if "route" in f and not ROUTE_RE.match(str(f["route"])): return "menus.floating.route is an app screen name"
    return None

def validate_theme_layer(key: str, override, existing: dict) -> str | None:
    """Theme-specific checks (→ 422): hex/enums, then WCAG contrast of every combination this layer takes part in."""
    if not isinstance(override, dict) or "theme" not in override: return None
    if key.startswith("lang:"): return None  # rejected by validate_layer
    if err := validate_theme(override["theme"]): return err
    ls = {**existing, key: override}
    for combo in [("base",)] + [("base", k) for k in ls if k != "base"]:
        th = deep_merge(copy.deepcopy(BASE["theme"]), expand_theme_layer((ls.get("base") or {}).get("theme", {})))
        for k in combo[1:]: th = deep_merge(th, expand_theme_layer(ls[k].get("theme", {})))
        if err := check_contrast(th): return err
    return None



NO_MOODS = {"hush": {"moods": {"post": False}}}      # the one default a person's layer may hold: staff stopped them posting Moods (moods.py)

def user_overlay(cfg: dict, ul: dict) -> dict:
    """A per-person layer (R67) only takes things AWAY: features/modules/screens set false are OFF for this person; a true can't switch
    on what the layers above have OFF (the admin's master OFF wins)."""
    out = dict(cfg)
    for part in ("features", "modules", "screens"):
        if isinstance(ul.get(part), dict):
            cur = dict(cfg.get(part) or {})
            for k, v in ul[part].items():
                if v is False and k in cur: cur[k] = False
            out[part] = cur
    if ul.get("defaults") == NO_MOODS: out["defaults"] = deep_merge(cfg.get("defaults") or {}, NO_MOODS)
    return out      # no limits: for some a lower value is looser (cooldowns, minimum ages), so a person's layer never touches them

BASE["features"].update(dict.fromkeys(R112_ON, True))   # R112, last so no earlier default line puts them back OFF

# The new LoopVib look, ON for everybody (owner 27 Dec: "new look on, old off, with admin control"): app, web app, Ads Manager and website. The admin panel keeps its old look
# (each member of staff may choose another in the top bar). Every one of them can still be switched off in Admin, for all, for a group or for one person. Last, after the lines that put them OFF.
LOOK_ON = ("loopLook", "loopLetters", "loopPrint", "dayArc", "allPages", "quietPages", "areaScreens", "fiveFeels", "friendRings", "landingRing", "adworks.ringLook")
BASE["features"].update(dict.fromkeys(LOOK_ON, True))

# Money goes out or is earned only when the owner opens it (27 Dec): these three were ON in the code since the first version and only the server's payment lock (NO_PAYMENTS) held them.
# OFF here means OFF everywhere until a finance person switches them on in Admin; the lock can then come off without opening anything. After R112_ON and LOOK_ON on purpose.
MONEY_OFF = ("payouts", "paidLoops", "earn")
BASE["features"].update(dict.fromkeys(MONEY_OFF, False))
