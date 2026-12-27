"""Feature registry (India-only Admin Control §04): one typed list of every `features.<key>` switch, plus staged
percentage rollouts, safety/legal holds and rollback, on top of the existing config layers (config_resolver).

It does not add a second config system. Layers (base → country → zone → slab → lang) still decide a switch; this module
only *narrows* the result, after the layers, in this order (deny wins):
  1. protected keys (security / consent / E2EE / safety reporting) are always on — no layer, hold or rollout turns them off;
  2. a hold (kind safety | legal | parent) turns a key off everywhere;
  3. a key whose dependency is off is off;
  4. a published or paused rollout keeps the key on only for a stable cohort (sha256(salt:key:user) % 100 < pct);
     signed-out viewers count as outside the cohort until the rollout reaches 100 %.
Rollout lifecycle: draft → review → published ⇄ paused → archived → (restore) draft. Publishing needs a second staff
member (maker ≠ checker). Every publish is versioned; rollback restores the previous published version and
"last known good" is the version staff marked good. Stored in KV (appcfg / featureRollouts, featureHolds): no migration.
"""
import contextvars, hashlib, logging, re, secrets, time
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["feature-registry"])
CLIENT: contextvars.ContextVar = contextvars.ContextVar("vl_client", default=None)      # {platform, version} of the request being answered (flags_enforce)
STAFF = perm("config")

# key → (module, owner lane, sensitivity, depends on). Anything in BASE["features"] not listed is module "core",
# sensitivity "normal". Sensitivity: normal | money | protected.
# Money sub-switches have no dependsOn here on purpose: app-config mirrors each admin setting as stored, and the
# money master switch is enforced server-side by the money gate ("Not enabled"), see tests/test_v3.py.
# E2EE and safety reporting: holds, rollouts, modes (with their platform and version limits) and timed schedules can't touch them. An admin's own ON/OFF in the layers works exactly as before
# this registry (test_v5 speak up off, test_v6 e2ee off). Whether OFF should be refused altogether (spec §04) is the owner's decision.
PROTECTED = {"e2ee", "speakUp"}
META = {
    "groupInvites": ("hush", "vibeloop2", "normal", []), "collabRequests": ("glow", "vibeloop2", "normal", []), "discover": ("glow", "vibeloop2", "normal", []),
    "recall": ("glow", "vibeloop2", "normal", []), "postArchive": ("glow", "vibeloop2", "normal", []),
    **{k: ("glow", "vibeloop4", "normal", []) for k in ("createHub", "feedPrefs", "loops", "studioFx", "addonsHub", "catalog", "insights", "keepers", "levelUp", "memeMaker", "posterMaker", "socOriginals", "nearby")},
    **{k: ("money", "vibeloop3", "normal", []) for k in ("earn",)}, **{k: ("reach", "vibeloop3", "normal", []) for k in ("brandEnquiries",)},
    "chatExport": ("hush", "vibeloop4", "normal", []),  # R21; keep OFF until the Noto font pack (Indian scripts) is added
    "e2ee": ("hush", "vibeloop4", "protected", []), "speakUp": ("core", "vibeloop6", "protected", []),
    "money": ("money", "vibeloop3", "money", []), "tips": ("money", "vibeloop3", "money", []),
    "subscriptions": ("money", "vibeloop3", "money", []), "store": ("money", "vibeloop3", "money", []),
    "payouts": ("money", "vibeloop3", "money", []), "paidLoops": ("money", "vibeloop3", "money", []),
    "platformFees": ("money", "vibeloop3", "money", []), "ads": ("reach", "vibeloop3", "money", []),
    "promos": ("reach", "vibeloop3", "normal", []),
    "calls": ("hush", "vibeloop2", "normal", []), "callsV2": ("hush", "vibeloop2", "normal", ["calls"]),
    "groupCalls": ("hush", "vibeloop2", "normal", ["calls"]), "chatLock": ("hush", "vibeloop2", "normal", []),
    "hiddenVault": ("hush", "vibeloop2", "normal", []), "chatMedia": ("hush", "vibeloop2", "normal", []),
    "viewOnce": ("hush", "vibeloop2", "normal", []), "sendLater": ("hush", "vibeloop2", "normal", []),
    "fadeChat": ("hush", "vibeloop2", "normal", []), "readReceipts": ("hush", "vibeloop2", "normal", []),
    "typing": ("hush", "vibeloop2", "normal", []), "voiceNotes": ("hush", "vibeloop2", "normal", []),
    "hushSettings": ("hush", "vibeloop2", "normal", []), "chatBackup": ("hush", "vibeloop2", "normal", ["e2ee"]), "chatAutoBackup": ("hush", "vibeloop3", "normal", ["chatBackup"]), "webSealOpenApp": ("hush", "vibeloop3", "normal", ["e2ee"]),
    "live": ("glow", "vibeloop1", "normal", []), "liveCamera": ("glow", "vibeloop1", "normal", ["live"]),
    "watchParty": ("glow", "vibeloop1", "normal", ["live"]), "searchV2": ("glow", "vibeloop2", "normal", []),
    "highlights": ("glow", "vibeloop2", "normal", []), "blinkStickers": ("glow", "vibeloop2", "normal", []),
    "commentsV2": ("glow", "vibeloop2", "normal", []), "echoes": ("glow", "vibeloop2", "normal", []),
    "autoCaptions": ("glow", "vibeloop6", "normal", ["videoRender"]), "cutroomMix": ("glow", "vibeloop6", "normal", ["videoRender"]), "cutroomLooks": ("glow", "vibeloop2", "normal", ["videoRender"]),
    "orbit": ("glow", "vibeloop4", "normal", ["places"]), "qrTokens": ("core", "vibeloop4", "normal", []),
    # V2 Glow discovery (#349, vibeloop5) — owner names in ALIASES point here; listed once their module adds them to BASE
    **{k: ("glow", "vibeloop5", "normal", []) for k in ("timeBox", "discoveryReset", "moodDiscovery", "loopTrails", "loopPulse", "communityQuestions",
                                                         "momentCards", "dailyDigest", "skillJourney", "creatorRequests", "focusViewing", "communityPremiere", "library")},
}
# New sections (owner, 30 Nov): everything OFF. They act in both sections, so each has a switch per section as well (PAIRED).
NEW_OFF = {"worthit": [], "worthitBest": ["worthit"], "worthitReviews": ["worthit", "reviews"], "worthitShops": ["worthit"],
           "priceCompare": ["oneTap"], "partnerReviews": ["oneTap", "reviews"],      # R143 (price_compare.py)
           "travel": [], **{"travel" + x: ["travel"] for x in ("About", "Sights", "Stays", "Food", "Ways", "Help", "List", "Trips", "Guide", "Alerts", "Plan", "Street", "Map", "SendPlace", "GoogleLink", "Parking")}, "travelOfflineMap": ["travel", "travelMap"], "travelNearMe": ["travel", "travelMap"], "travelReviews": ["travel", "travelMap"], "travelRoadAlerts": ["travel", "travelMap"], "travelPnr": ["travel"], "travelBooking": ["travel", "travelPnr"], "travelDriveAlerts": ["travel", "travelMap", "travelRoadAlerts"], "travelVillages": ["travel", "travelMap"], "travelSuggest": ["travel", "travelMap"], "travelHistory": ["travel", "travelMap"], "travelRoute": ["travel", "travelMap"], "travelCost": ["travel"], "travelGo": ["travel", "travelMap", "travelStreets"], "travelLines": ["travel", "travelMap"], "travelLive": ["travel", "travelMap", "travelLines"], "travelBookLinks": ["travel"], "travelLocal": ["travel"], "travelRetiring": ["travel", "travelLocal"], "travelRoadNotes": ["travel", "travelMap"], "travelSheet": ["travel", "travelTrips"], "travelTickets": ["travel", "travelTrips"], "travelPhrases": ["travel"], "travelGems": ["travel", "travelMap"], "travelReelPlan": ["travel"], "travelPicks": ["travel", "travelMap"], "travelEmergency": [], "travelRental": ["travel", "travelMap"], "travelChargers": ["travel", "travelMap"], "travelNight": ["travel", "travelMap"], "travelPublic": ["travel", "travelMap"], "travelFit": ["travel", "travelMap"], "travelPets": ["travel", "travelMap"], "travelMap3d": ["travel", "travelMap"], "travelFilter": ["travel", "travelMap"], "travelStreets": ["travel", "travelMap"], "travelForYou": ["travel", "travelMap"], "travelAsk": ["travel", "travelMap"], "travelEverywhere": ["travel", "travelMap", "travelStreets"], "travelHome": ["travel"], "travelCity3d": ["travel", "travelMap"], "travelMapVideo": ["travel", "travelMap", "travelCity3d", "storyMaker"], **{"travel" + x: ["travel", "travelMap"] for x in ("Metro", "Bus", "Flights")}, "mapGround": ["travel", "travelMap"], "mapClusters": ["travel", "travelMap"], "mapSavedFilters": ["travel", "travelMap"], "view360": [],   # R154 places and travel (travel.py)
           "oneTap": [], "location": [], "silentMessages": [], "membersPosts": [],   # audit-A H8 silent send; R105 members-only posts (vibeloop2 server)
           "hinglishTyping": [], "tanglishTyping": [], "indicTyping": [], "ticketAutoCategory": [], "learnReadNext": [], "mediaHelpers": [], "mediaSizes": [],   # R71 (vibeloop4 app items)
           **{"oneTap" + x: ["oneTap"] for x in ("Food", "Ride", "Parcel", "Grocery", "Flights", "Hotels", "Gifts", "Orders")}, "oneTapDeals": ["oneTap", "businessBuzz"]}      # deals are the offers shops publish with businessBuzz
from .loop_modules import MODULES as _LOOP_MODULES  # noqa: E402  R155: 21 modules, each with a Hush and a Glow side, all OFF
NEW_OFF.update({k: [] for k in _LOOP_MODULES})
META.update({k: ("core", "vibeloop4" if k != "location" else "vibeloop2", "normal", d) for k, d in NEW_OFF.items()})
META.update({"indicTyping": ("hush", "vibeloop7", "normal", [])})
META.update({"comparePosts": ("glow", "vibeloop4", "normal", ["creatorAnalytics"])})
META.update({"soundsNearMe": ("glow", "vibeloop4", "normal", ["sounds"])})
META.update({"langDrafts": ("core", "vibeloop2", "normal", [])})   # R84 machine-drafted app strings, OFF until native review
META.update({"mapGround": ("glow", "vibeloop2", "normal", ["travel", "travelMap"])})
META.update({"mapClusters": ("glow", "vibeloop2", "normal", ["travel", "travelMap"]), "mapSavedFilters": ("glow", "vibeloop2", "normal", ["travel", "travelMap"])})   # 28 Dec release gate LV-G09   # 27 Dec: with no map background the phone draws its own ground (travel.py)
# R185 item 2 (8 Dec): area masters, parents over the per-feature switches; ON by default (released). Turning one OFF refuses NEW actions (flags_enforce RULES).
META.update({"messaging": ("core", "vibeloop2", "normal", []), "discovery": ("core", "vibeloop2", "normal", [])})
# Hush keys that had no META (vibeloop7's admin-switch audit, 5 Dec): owner, module, needs. Defaults unchanged (vibeloop2).
META.update({k: ("hush", "vibeloop2", "normal", d) for k, d in {
    "callLinks": ["calls"], "groupCallRooms": ["calls"], "chatBubble": [], "chatCopy": [], "chatGames": [], "chatPrivacyMode": [], "moodCircle": [],
    "moodMedia": [], "sealed": [], "slashCommands": [], "smartChips": [], "snaps": [], "voiceTranscripts": [], "broadcastChannels": [], "post2chat": [],
    "hushToGlow": [], "regionalCommunities": ["towns"], "hushCatchUp": []}.items() if k not in META})   # R162: typing help for Bengali, Gujarati, Gurmukhi, Odia, Telugu, Kannada, Malayalam (app: lib/indicTyping.ts), OFF
META.update({"autoEditOneTap": ("glow", "vibeloop7", "normal", ["autoEdits", "videoTimeline"])})   # R125 one-tap edit plan (video_ops.py), OFF
META.update({"autoQuotes": ("glow", "vibeloop7", "normal", ["autoHighlights"])})   # L1383 quotes from the video's own captions and its energy, OFF
META.update({"autoTeaser": ("glow", "vibeloop7", "normal", ["autoHighlights", "videoRender"])})   # L1384 teaser from highlights via cutroom, OFF
META.update({"autoHighlights": ("glow", "vibeloop7", "normal", ["autoEdits", "videoTimeline"])})   # L1356/L1355/L1364 energy curve, chapters, clip picks (video_ops.py kind story), OFF
META.update({"autoLook": ("glow", "vibeloop7", "normal", ["autoEdits", "videoTimeline"])})   # R125 look suggestions (video_ops.py) and taking one (PATCH /posts/{pid} lens), OFF
META.update({"autoDub": ("glow", "vibeloop7", "normal", ["autoEdits", "videoTimeline"])})   # R49/R125 dubbing (dubbing.py): our own speech-to-text, translation and voices, OFF
# Admin audit (tab vibeloop7, ADMIN_SWITCH_GAPS): the AI switches had no META line. Owner lane from each file's own header or first commit;
# no dependsOn, so nothing that is on today can be closed by a parent, and no default changes.
META.update({k: ("core" if k in ("ai_saathi", "ai_signup", "ai_abuse", "ai_spam", "ai_fraud") else "glow", "vibeloop2", "normal", [])
             for k in ("ai_abuse", "ai_feed", "ai_saathi", "ai_search", "ai_signup", "ai_suggest", "ai_spam", "ai_fraud")}, trainTwoPeople=("core", "vibeloop15", "normal", []))       # R71 models (ai.py: features.ai_<name>), OFF
META.update({"aiLabels": ("glow", "vibeloop3", "normal", []),            # ONE LIST 1507 "made with AI" label; studioWrite (vibeloop3) depends on it
             "linkPreviews": ("core", "vibeloop5", "normal", []),        # ONE LIST 191; the server fetches pages, so its owner is the security lane
             "emojiSuggest": ("hush", "vibeloop2", "normal", []),        # emoji suggestions while typing (app SuggestBar), ON in the app by default
             "saathiVoice": ("core", "vibeloop2", "normal", []),         # EM-09-048 voice consent for Saathi, OFF
             "speechInput": ("core", "vibeloop2", "normal", []),         # EM-09-003 voice typing, whisper on our server, OFF
             "speechOutput": ("core", "vibeloop2", "normal", [])})       # EM-09-004 read aloud, Piper on our server, OFF
META.update({"chatbot": ("core", "vibeloop2", "normal", []),             # R44 item 10: the Saathi section's master switch, OFF
             "quickPolish": ("hush", "vibeloop2", "normal", []),         # languages: tidy a message before sending (app only), ON (released)
             "phrasebook": ("hush", "vibeloop2", "normal", [])})         # languages: ready phrases in other languages (app only), ON (released)
# R90 (vibeloop8): jobs marketplace + interviews, credits wallet (points only, never bought or cashed out: R78). OFF.
META.update({k: ("hush", "vibeloop2", "normal", []) for k in ("editHistory", "forwardLabel")})      # editHistory ON only once the app says, where one edits, that others can see the earlier text (vibeloop5)
META["liveReactionCounts"] = ("glow", "vibeloop9", "normal", [])      # L1606, read in live_counts.after_react
META["deviceRateLimit"] = ("core", "vibeloop9", "normal", [])      # L64, read in ratelimit.enforce_write
# Admin-switch audit (tab vibeloop7, 5 Dec): keys the admin could switch without an owner, module or dependsOn. Defaults unchanged.
# No dependsOn on purpose: a parent that is OFF would switch these OFF (sweep in resolve), which would change what people get today.
META.update({k: ("core", "vibeloop9", "normal", []) for k in ("appLinks", "blueprint", "draftBridge", "emailOldAddress", "securityMail", "focusSwitch", "hopBack", "navV2",
                                                              "noticeGrouping", "onboardingV2", "realtime", "rtlLayout", "settingsSearch")})
META.update({k: ("glow", "vibeloop9", "normal", []) for k in ("blog", "hlsRenditions", "mediaDownloads", "news", "polls", "richReplies")})
META["postsDownloads"] = ("glow", "vibeloop5", "normal", ["mediaDownloads"])
META["chatPhotos"] = ("core", "vibeloop5", "normal", [])   # R184 item 4: photos in chats
META["chatVideos"] = ("core", "vibeloop5", "normal", [])   # R184 item 4: videos in chats
META["chatDocuments"] = ("core", "vibeloop5", "normal", [])   # R184 item 4: documents in chats
META["chatContacts"] = ("core", "vibeloop5", "normal", [])   # R184 item 4: contact cards in chats
META["playerSpeedChip"] = ("glow", "vibeloop5", "normal", [])   # R184 item 3: app-enforced presentation (no server check)
META["playerAutoplay"] = ("glow", "vibeloop5", "normal", [])   # R184 item 3: app-enforced presentation
META["playerSoundOn"] = ("glow", "vibeloop5", "normal", [])   # R184 item 3: app-enforced presentation
META["playerCaptions"] = ("glow", "vibeloop5", "normal", [])   # R184 item 3: NEW, OFF; shows existing caption tracks only
META["postsSave"] = ("glow", "vibeloop5", "normal", [])   # R184 item 2: save a post to your account (released, ON)
META["flicksDownloads"] = ("glow", "vibeloop5", "normal", ["mediaDownloads"])   # R184 item 1: new surface, OFF; checked by the R187 section 20 routes (vibeloop4)
META["storiesDownloads"] = ("glow", "vibeloop5", "normal", ["mediaDownloads"])   # R184 item 1: new surface, OFF; checked by the R187 section 20 routes (vibeloop4)   # R184 item 1: post downloads (released surface, ON), on top of mediaDownloads
META.update({"leadForms": ("reach", "vibeloop9", "normal", []), "assessments": ("glow", "vibeloop9", "normal", []), "internships": ("glow", "vibeloop9", "normal", []),
             "gameRewards": ("glow", "vibeloop9", "normal", [])})      # r78_rewards masters
META.update({k: ("core", "vibeloop9", "protected", []) for k in ("outbox", "push")})      # essential: turning either off is weaker (settings_guard.PROTECT, owner only)
META.update({k: ("hush", "vibeloop5", "normal", []) for k in ("mysteryDrop", "togetherTimer", "placeDrop")})   # L1792: chat cards the released app has, ON
META["chatSafety"] = ("hush", "vibeloop4", "normal", [])
META["safetyNumbers"] = ("hush", "vibeloop2", "normal", ["e2ee"])   # P11
# Safety keys (tab vibeloop7's admin audit, vibeloop1 5 Dec): owner lane, module and what each needs; defaults unchanged.
META.update({"duressPin": ("hush", "vibeloop5", "privacy", []), "screenProtection": ("hush", "vibeloop4", "privacy", []), "safeSearch": ("glow", "vibeloop5", "privacy", []),
             "copyrightFlow": ("glow", "vibeloop5", "normal", []), "wellbeing": ("core", "vibeloop4", "normal", []), "kindNudge": ("glow", "vibeloop2", "normal", []),
             "vouches": ("glow", "vibeloop4", "normal", []), "publicGroups": ("hush", "vibeloop2", "normal", []), "groupsNearMe": ("hush", "vibeloop8", "normal", ["publicGroups"]), "communityGroups": ("hush", "vibeloop3", "normal", []),
             "showNotReady": ("core", "vibeloop4", "staff", []), "demoMode": ("core", "vibeloop5", "staff", [])})
STAFF_ONLY = frozenset(k for k, m in META.items() if m[2] == "staff")      # development aids: never ON for people in production (routes_config.app_config)
META["tonePreview"] = ("hush", "vibeloop6", "normal", [])
META["chatMultiSelect"] = ("hush", "vibeloop6", "normal", [])
META["contactLookOneWay"] = ("core", "vibeloop3", "normal", ["contactMatch"])
META["glowMessages"] = ("glow", "vibeloop3", "normal", [])
META["mentionJump"] = ("hush", "vibeloop6", "normal", [])
META["photoShrink"] = ("core", "vibeloop6", "normal", [])   # starts OFF; a crash fix for very big photos
META["videoShrink"] = ("core", "vibeloop2", "normal", [])   # starts OFF; smaller videos before upload (M09)
META["uploadQualityEach"] = ("core", "vibeloop5", "normal", [])   # 15 Dec owner "OK all": choose 720p, HD or Original for each upload
META["chatMultiSend"] = ("hush", "vibeloop6", "normal", [])   # L1203/L1204/L1208, OFF
META["multiIdentity"] = ("glow", "vibeloop6", "normal", [])   # L1179, OFF
META["townBoard"] = ("hush", "vibeloop6", "normal", [])   # L1025/L1329, OFF
META["townPolls"] = ("hush", "vibeloop6", "normal", [])   # L1330, OFF
META["townMedia"] = ("hush", "vibeloop6", "normal", [])   # L120, OFF
META["townFiles"] = ("hush", "vibeloop6", "normal", [])   # L1246, OFF
META["languagePulse"] = ("glow", "vibeloop6", "normal", [])   # L1151, OFF
META["nammaVoice"] = ("glow", "vibeloop6", "normal", ["audioPosts"])   # L992, OFF
META["campusBuzz"] = ("hush", "vibeloop6", "normal", [])   # L997, OFF
META["matchVibes"] = ("glow", "vibeloop6", "normal", [])   # L998, OFF
META["hookTemplates"] = ("glow", "vibeloop6", "normal", [])   # L1101, OFF
META["snapScore"] = ("hush", "vibeloop6", "normal", ["snaps"])
META["friendMap"] = ("glow", "vibeloop6", "normal", ["orbit"])
META["stitch"] = ("glow", "vibeloop6", "normal", ["duets"])
META["spotlight"] = ("glow", "vibeloop6", "normal", [])
META["vibeId"] = ("glow", "vibeloop7", "normal", [])   # R167-01
META["vibeConstellation"] = ("glow", "vibeloop7", "normal", [])   # R167-04
META["vibeTrace"] = ("glow", "vibeloop7", "normal", [])   # R167-07
META["vibeCapsule"] = ("glow", "vibeloop7", "normal", [])   # R167-08 (Glow part; needs addons.glow.capsules, asked by routes_addons)
META["roundVideo"] = ("hush", "vibeloop5", "normal", ["chatMedia", "chatVideos"])   # round video messages
META["vibeCapsulePlace"] = ("glow", "vibeloop7", "normal", ["vibeCapsule"])   # R167-08 place capsules (location: asked by location_gate.allowed)
META["vibeEcho"] = ("glow", "vibeloop7", "normal", ["echoes"])   # R167-09
META["vibeArchive"] = ("glow", "vibeloop7", "normal", [])   # R167-10
META["vibeFlow"] = ("glow", "vibeloop7", "normal", [])   # R167-15
META["vibeStage"] = ("glow", "vibeloop3", "normal", [])   # R167-16
META["avatarWorkshop"] = ("both", "LoopVib15", "normal", [])   # staff only
META["avatarMaker"] = ("core", "vibeloop6", "normal", [])
META["avatarPeople"] = ("core", "LoopVib15", "normal", ["avatarMaker"])
META["tonePreview"] = ("hush", "vibeloop6", "normal", [])
META["chatMultiSelect"] = ("hush", "vibeloop6", "normal", [])
META["mentionJump"] = ("hush", "vibeloop6", "normal", [])
META["quietKeyboard"] = ("hush", "vibeloop4", "normal", ["hiddenVault"])
META["moodSearch"] = ("glow", "vibeloop4", "normal", ["safeSearch"])
META["vaultTap"] = ("hush", "vibeloop4", "normal", ["hiddenVault"])
META["moodGlow"] = META["moodCity"] = ("hush", "vibeloop2", "normal", ["statuses"])
META["resumeScreen"] = ("core", "vibeloop4", "normal", [])
META["callScreenShare"] = ("hush", "vibeloop4", "normal", ["callsV2"])
META["nearCopies"] = ("core", "vibeloop7", "normal", [])     # R71 near_copies.py
META["sameVideo"] = ("core", "vibeloop7", "normal", [])     # M8, also near_copies.py
META["qualifiedViews"] = ("glow", "vibeloop7", "money", ["watchEvents"])     # view_quality.py
META["digestHour"] = ("glow", "vibeloop7", "normal", [])     # R71 notif_rules.py: the daily bundle at their usual reading time
META["joinAlerts"] = ("hush", "vibeloop7", "normal", [])     # R71 join_alerts.py
META["businessPlans"] = ("core", "vibeloop7", "normal", [])     # R153
META["phoneAccounts"] = ("core", "vibeloop7", "normal", [])     # R153 up to 5 accounts with one mobile number (phone_accounts.py). ON needs the app that knows chooseAccount
META["businessPage"] = ("core", "vibeloop7", "normal", [])     # R153
META["accountTypes"] = ("core", "vibeloop7", "normal", [])     # R153 a person may move to a professional or organisation account (routes_account_mode.py), ON as released
META["moodPick"] = ("glow", "vibeloop4", "normal", [])
META["passwordChange"] = ("core", "vibeloop2", "normal", [])
META["blinkShots"] = ("glow", "vibeloop2", "normal", [])
META["audioSlides"] = ("glow", "vibeloop2", "normal", ["audioPosts"])
META["signupId"] = ("glow", "vibeloop3", "high", ["trust", "trustVault"])  # R193 sign-up ID proof
META["recovery"] = ("core", "vibeloop3", "normal", [])  # L1776 recovery: last tab, safe mode, troubleshooting details
META["adultBlock"] = ("glow", "vibeloop3", "high", [])  # R193 18+ block
META["sectionAge"] = ("glow", "vibeloop3", "high", [])  # R193 section ages
META["teenSignup"] = ("core", "vibeloop3", "high", [])  # R193 16-17 sign-up with guardian consent
META["relatedPosts"] = ("glow", "vibeloop2", "normal", ["safeSearch"])
META["safetySignals"] = ("core", "vibeloop4", "normal", [])
META["contactMatch"] = ("core", "vibeloop2", "normal", [])
META["callHold"] = ("hush", "vibeloop2", "normal", ["callsV2"])
META["commentRules"] = ("glow", "vibeloop2", "normal", [])
META["colourSearch"] = ("glow", "vibeloop2", "normal", ["safeSearch"])
META["moodSearch"] = ("glow", "vibeloop4", "normal", ["safeSearch"])
META["passkeys"] = ("core", "vibeloop2", "normal", [])
META["imageAlt"] = ("glow", "vibeloop2", "normal", [])
META["silentMessages"] = ("core", "vibeloop2", "normal", [])
META["membersPosts"] = ("core", "vibeloop2", "normal", [])
META["piiEncrypted"] = ("core", "vibeloop5", "normal", [])   # R113 email/phone blind-index lookups (pii.py); OFF until the backfill is verified
META["coupons"] = ("core", "vibeloop5", "normal", ["subscriptions"])   # coupon codes for plans; OFF
META["couponWhy"] = ("core", "vibeloop5", "normal", ["coupons"])
META["moneyReminders"] = ("core", "vibeloop5", "normal", [])   # C/77: a price quote about to end, a campaign that used 80% of its budget; OFF
META["staff_scopes"] = ("core", "vibeloop5", "protected", [])   # R136 item 6, OFF
META.update({k: ("glow", "vibeloop3", "normal", ["adsManager"]) for k in ("adworks.trustcheck", "adworks.advertiserType", "adworks.studioCreatives", "adworks.trustedSeal", "adworks.looks", "adworks.autosave", "adworks.measure", "adworks.adLibrary")})   # R132/R114 web, OFF
META.update({"adworks.adLibraryPublic": ("glow", "vibeloop3", "normal", ["adworks.adLibrary"])})   # gap L1552: the Ad Library signed out too, OFF
META.update({"adworks.linkRecheck": ("glow", "vibeloop3", "normal", ["adsManager"])})   # gap L1525: approved ad links checked again hourly, OFF
META.update({"uploadHealthGate": ("core", "vibeloop3", "normal", [])})   # gap L1544, OFF
META["voiceSearch"] = ("core", "vibeloop8", "normal", [])      # search by speaking (words on the phone), OFF
META.update({"searchMoreTypes": ("glow", "vibeloop3", "normal", [])})   # gap L362, OFF
META.update({k: ("glow", "vibeloop4", "normal", ["adsManager"]) for k in ("adsEasy", "adsHold", "adsSlots", "adsAge", "adsGender", "adsDevice", "adsReadLang", "adsSmallZones", "adsCircle", "adsDayReports", "adsFormatPage", "adsFestival", "adsOffer", "adsReach", "adsVersions")}); META["adsRajiFill"] = ("glow", "vibeloop4", "normal", ["adsEasy"]); META["adsSlotPrices"] = ("glow", "vibeloop4", "normal", ["adsSlots"])      # small-shop ads, OFF
META["adsBudgetChange"] = ("glow", "vibeloop3", "normal", ["adsManager"])      # R177, OFF
META["adsManagerApp"] = ("glow", "vibeloop3", "normal", ["adsManager"])      # the separate Ads Manager app (plan step 2), OFF
META["learnRoute"] = ("glow", "vibeloop4", "normal", [])      # R186 Learn Route, OFF
META["learnRouteMobile"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteWeb"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteLanding"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteAdsWeb"] = ("glow", "vibeloop4", "normal", ["learnRoute", "adsManager"])      # R186 Learn Route, OFF
META["learnRouteAdsMobile"] = ("glow", "vibeloop4", "normal", ["learnRoute", "adsManager"])      # R186 Learn Route, OFF
META["learnRouteSearch"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRoutePhysical"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteOnline"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteNavigate"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteMap"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRoutePlanner"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteSaved"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteFree"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRoutePaid"] = ("glow", "vibeloop4", "money", ["learnRoute"])      # R186 Learn Route, OFF
META["learnRouteFeatured"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteHush"] = ("hush", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteGlow"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteNotify"] = ("glow", "vibeloop4", "normal", ['learnRoute'])      # R186 Learn Route, OFF
META["learnRouteAds"] = ("glow", "vibeloop4", "normal", ["learnRoute", "adsManager"])      # R186 Learn Route, OFF
META.update({"partnerHubRoles": ("reach", "vibeloop3", "normal", ["adsManager"])})   # R169 §9, OFF
META["trustAutoDecide"] = ("core", "vibeloop4", "normal", ["trust"])      # owner 12 Dec, OFF
META["invoiceRegister"] = ("money", "vibeloop4", "money", [])      # R193 register, OFF
META["invoiceNotice"] = ("money", "vibeloop4", "money", [])      # R193 receipt notice, OFF
META["shopShipping"] = ("money", "vibeloop4", "normal", ["bizCatalog"])      # owner decision 5, OFF
META["earlyAccess"] = ("money", "vibeloop4", "money", [])      # L1415, OFF
META["adsPerson"] = ("ads", "vibeloop4", "money", [])      # owner 12 Dec: per-person ads ON/OFF, ON by default
META["taxRules"] = ("money", "vibeloop4", "money", [])      # owner decision 2, OFF
META["glowWeb"] = ("reach", "vibeloop9", "normal", [])      # owner 21 Dec: Glow videos on the website, OFF
META["webOfflineShell"] = ("reach", "vibeloop14", "normal", [])      # 27 Dec: the web app opens without a network, OFF
META["lookVersions"] = ("website", "vibeloop4b", "normal", [])      # 27 Dec: versions of a website's look, OFF
META["rjiLinkCheck"] = ("rji", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["linkShopPrice"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["speedAlert"] = ("map", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["photo360"] = ("media", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["mapFlyThrough"] = ("map", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["mapOfflineSize"] = ("map", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["mapHours"] = ("map", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["mapCrowds"] = ("map", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingStories"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingLanguages"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingRing"] = ("website", "vibeloop2", "normal", [])      # owner 26 Dec: the website's new look, OFF
META["landingStudio"] = ("website", "vibeloop11", "normal", ["landingRing"])      # 27 Dec: the Studio page's own sections, OFF
META["landingCounter"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["deadLinks"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["linkStats"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["shortLinks"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["readLater"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["linkCardStyle"] = ("links", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingDownloadQr"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webSplitView"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webPopOut"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webDragDrop"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webLargeText"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webDesktopNotices"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["webShortcuts"] = ("web", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingPartners"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingA11y"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingStatus"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingPress"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["landingSearch"] = ("website", "vibeloop3", "normal", [])      # vl3 26 Dec, OFF
META["landingCompare"] = ("website", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesForms"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesAnalytics"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesSeo"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesDomains"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesVersions"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesRaji"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesPrint"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesDownloads"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesIdCards"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesCards"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesBio"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesBusiness"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitesResume"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sites"] = ("sites", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteReport"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteCalm"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteTheatre"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteFestivals"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteClipShare"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteTranscript"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["sitePlaylists"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteStateShelf"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteLangFilter"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteLive"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["siteChapters"] = ("reach", "vibeloop9", "normal", [])      # vl9 21 Dec idea, OFF
META["madeInDharmapuri"] = ("reach", "vibeloop9", "normal", ["campaignMirror"])      # idea 12: monthly "Made in Dharmapuri" story slot, OFF
META["campaignMirror"] = ("reach", "vibeloop4", "normal", [])      # 41 decisions #32: web campaigns on the public site, OFF
META["makeSend"] = ("reach", "vibeloop3", "normal", [])      # make and send: one form for staff, OFF
META["adsMoreBids"] = ("glow", "vibeloop4", "normal", ["adsManager"])      # vl5 audit #44: CPA/CPE/day/whole-run bids, OFF
META["forgotPassword"] = ("core", "vibeloop4", "normal", [])      # vl5 audit #31: forgot password by code, OFF
META["leadChat"] = ("glow", "vibeloop4", "normal", ["adsManager"])      # owner 12 Dec leads part B: chat with a lead, a group per form, OFF
META["rjiPricesLimits"] = ("core", "vibeloop5", "money", ["rji"])
META["creditsLow"] = ("money", "vibeloop5", "normal", ["money"]); META["planPause"] = ("money", "vibeloop5", "normal", ["money"]); META["buyerGstin"] = ("money", "vibeloop5", "normal", ["money"]); META["debitNotes"] = ("money", "vibeloop5", "money", ["money"])
META["payNotDone"] = ("money", "vibeloop5", "normal", ["money"]); META["payMail"] = ("money", "vibeloop5", "normal", ["money"]); META["ownBills"] = ("core", "vibeloop5", "normal", []); META.update({k: ("core", "vibeloop5", "normal", ["ownBills"]) for k in ("ownBillsFiles", "ownBillsOffice", "ownBillsShare")})      # notices about a payment, OFF
META["proformaInvoice"] = ("money", "vibeloop5", "money", [])      # proforma invoice before paying, OFF
META["invoicePdf"] = ("money", "vibeloop4", "money", [])      # R193 invoice PDFs, OFF
META["adsPrepayFull"] = ("money", "vibeloop4", "money", ["adsManager"])      # R191 pay before start, OFF
META["adworks.ctaByGoal"] = ("glow", "vibeloop4", "normal", ["adsManager"])      # R191 buttons by goal, OFF
META["rootedWarning"] = ("core", "vibeloop4", "normal", [])      # L1528 rooted-phone warning, OFF
META["adsManagerApp"] = ("glow", "vibeloop4", "normal", ["adsManager"])      # R180 Ads Manager section in the app, OFF
# vibeloop7's switch audit: Ads keys that had no META. Owner and module only; no dependencies are added, so nothing changes what is on or off
# (adworks.ai and adworks.learn are R112_ON and must not start following adsManager).
META.update({"adsManager": ("glow", "vibeloop3", "normal", []), "adworks.ai": ("glow", "vibeloop3", "normal", []), "adworks.learn": ("glow", "vibeloop3", "normal", []),
             "adsGuide": ("glow", "vibeloop3", "normal", [])})
META.update({"adPools": ("reach", "vibeloop3", "normal", ["adsManager"])})   # R170 (a), OFF
META.update({"adZones": ("reach", "vibeloop3", "normal", ["adsManager"])})   # R170 (c), OFF
META.update({"adGroups": ("reach", "vibeloop3", "normal", ["adsManager"])})   # L1549, OFF
META.update({"bizWebhooks": ("reach", "vibeloop3", "normal", ["adsManager"])})   # L277, OFF
META.update({"riskCases": ("core", "vibeloop9", "normal", [])})   # owner 20 Dec audit: fraud case desk, OFF
META.update({"devDocs": ("reach", "vibeloop9", "normal", [])})   # owner 20 Dec audit: developer page, docs only, OFF
META.update({"approvalFlows": ("core", "vibeloop9", "normal", [])})   # owner 20 Dec audit: approval steps on maker-checker, OFF
META.update({"rulePrecedence": ("core", "vibeloop9", "normal", []), "configPropagation": ("core", "vibeloop9", "normal", [])})   # owner 20 Dec spec S20-01/02, OFF
META.update({"adCoupons": ("reach", "vibeloop3", "normal", ["adsManager"])})   # L1485 promo codes for ad credit, OFF
# Admin-switch audit (vibeloop7, 5 Dec): who owns these, where they sit and what they need. Defaults unchanged (all OFF); "money" puts a
# switch among the money switches (settings_guard), so turning it on goes through the money-switch rules. Cash prizes are legally blocked.
META.update({
    "rewardCash": ("money", "vibeloop5", "money", []), "winnerDetails": ("glow", "vibeloop5", "privacy", []),
    "rewardCoupon": ("money", "vibeloop5", "money", []), "rewardGift": ("money", "vibeloop5", "money", []),
    "rewardBadge": ("glow", "vibeloop5", "normal", []),
    "gamingPassport": ("glow", "vibeloop5", "normal", []), "proPassport": ("glow", "vibeloop5", "normal", []),
    "reviews": ("glow", "vibeloop3", "normal", []), "productReviews": ("money", "vibeloop3", "money", []),      # routes_reviews already needs reviews, money and store
    "brandDrops": ("reach", "vibeloop3", "normal", []), "businessBuzz": ("reach", "vibeloop3", "normal", []),
    "areaPlans": ("money", "vibeloop3", "money", []),
})
META.update({k: ("glow", "vibeloop3", "normal", ["adsManager"]) for k in ("adworks.appeals", "adworks.teamRoles")})
META.update({k: ("glow", "vibeloop3", "normal", ["adsManager"]) for k in ("adworks.compose", "adworks.audiences", "adworks.installs", "adworks.creativeLibrary", "adworks.team", "adworks.leadsInbox", "adworks.placeRadius")})   # released pages, ON
META.update({k: ("glow", "vibeloop5", "normal", ["adsManager"]) for k in ("adworks.newCampaigns", "adworks.walletTopup")})   # 12 Dec coverage sweep, ON
META["adworks.hushLanding"] = ("hush", "vibeloop3", "normal", [])      # the Hush business landing sits outside the Ads Manager
META["leadForms"] = ("glow", "vibeloop3", "normal", [])      # HGV2-13; no dependsOn, so nothing that is on today changes
META["adworks.planner"] = ("glow", "vibeloop3", "normal", ["adsManager"])      # L1044 Campaign Planner, OFF
META["shopGoodsFirst"] = ("glow", "vibeloop4", "normal", ["shop"])      # OFF
META["adworks.simple"] = ("glow", "vibeloop4", "normal", ["adsManager"])      # OFF
META["adworks.ringLook"] = ("glow", "vibeloop2", "normal", ["adsManager"])      # OFF
META["adworks.brandSwitch"] = ("glow", "vibeloop3", "normal", ["adsManager"])      # L347, OFF
META.update({k: ("glow", "vibeloop3", "normal", ["adsManager", "adNumbersFloor"]) for k in ("adworks.audienceReport", "adworks.abTests")})      # exact reach can give away a small group (vibeloop8)
META["adworks.testEvents"] = ("glow", "vibeloop3", "normal", ["adsManager", "adworks.measure"])     # owner's screen 13
META.update({"jobs": ("core", "vibeloop8", "normal", []), "credits": ("core", "vibeloop8", "normal", [])})
META.update({"hoodPlus": ("core", "vibeloop8", "normal", [])})
META["leadFormWords"] = ("core", "vibeloop3", "normal", ["leadForms"])   # R114 port
META.update({k: ("glow", "vibeloop3", "normal", []) for k in ("publicSite.sharePage", "publicSite.discover", "publicSite.embed", "publicSite.player", "publicSite.webApp", "publicSite.views")})     # owner docs B 58 + 61
META["adsDelivery"] = ("glow", "vibeloop3", "normal", ["adsManager"])     # R114 port
META["feedPrecompute"] = ("glow", "vibeloop9", "normal", [])     # scale: For You from a precomputed pool, keyset pages (feed_scale.py)
META["vibemojiPictures"] = ("core", "vibeloop5", "normal", [])   # V4
META["leadFormReview"] = ("core", "vibeloop8", "normal", ["leadForms"])
META["adsOutcomeBilling"] = ("core", "vibeloop8", "normal", ["adsManager"])   # R135 §8
META.update({"trust": ("core", "vibeloop8", "normal", []), **{k: ("core", "vibeloop8", "normal", ["trust"]) for k in ("trustVault", "realmark", "trustcheck", "sealsGlow", "sealsHush", "professionPlans")}})   # R123   # R114: new/edited lead forms wait for staff review
META.update({"quietDays": ("hush", "vibeloop2", "normal", ["push"]), "pushBundles": ("glow", "vibeloop2", "normal", ["push"])})   # audit E/039, E/036, OFF
META["officialMeetings"] = ("glow", "vibeloop8", "normal", [])
META["meetingPages"] = ("glow", "vibeloop8", "normal", [])   # OFF
META["filterCatalog"] = ("glow", "vibeloop6", "normal", [])   # filter_catalog.py, OFF
META.update({"mojiFavs": ("hush", "vibeloop4", "normal", [])})   # E/079, OFF
META.update({"emojiKeyboard": ("core", "vibeloop3", "normal", [])})   # owner 4 Dec, OFF
META.update({"landingHelpAsk": ("core", "vibeloop3", "normal", [])})
META.update({k: ("core", "vibeloop5", "normal", []) for k in ("landingContact", "landingLogin", "landingSignup", "landingTour", "landingFaq", "landingOtherApps")})   # landing parts, released: ON   # owner 4 Dec, OFF
META.update({"mineSearch": ("glow", "vibeloop4", "normal", [])})   # E/085, OFF
META.update({"myPlans": ("core", "vibeloop4", "normal", [])})   # notes & plans, OFF
META.update({"viewOnceMark": ("hush", "vibeloop4", "normal", ["snaps"])})   # the viewer's name across view-once media, OFF
META.update({"callRelay": ("hush", "vibeloop4", "normal", ["calls"])})   # hide the network address in calls, OFF
META.update({"dualCamera": ("glow", "vibeloop4", "normal", [])})   # M15, OFF
META.update({"zapTools": ("hush", "vibeloop2", "normal", ["liveCamera"])})   # ONE LIST 574, OFF
META["webKeyWrap"] = ("hush", "vibeloop2", "normal", ["e2ee"])   # L1513, OFF
META["sealedCache"] = ("hush", "vibeloop2", "normal", [])   # L1512, OFF
META["postVersions"] = ("glow", "vibeloop4", "normal", [])      # R187 §19, OFF
META["draftsRecovery"] = ("glow", "vibeloop4", "normal", [])      # R187 §17, OFF (app-side; the server only lists it)
META.update({"dualFrame": ("glow", "vibeloop7", "normal", [])})   # ONE LIST 1072, OFF
META.update({"gameMatch": ("glow", "vibeloop7", "normal", ["chatGames"]), "gameSounds": ("glow", "vibeloop7", "normal", ["chatGames"]), "gameComputer": ("glow", "vibeloop7", "normal", ["chatGames"]), "gameHistory": ("glow", "vibeloop2", "normal", ["chatGames"]), "gameSkill": ("glow", "vibeloop2", "normal", ["gameMatch"])})   # a game with somebody you don't know, OFF
META.update({"feedLanguages": ("glow", "vibeloop2", "normal", []), "priceCheck": ("core", "vibeloop2", "normal", ["store"])})   # R71 (text_lang.py, price_check.py), OFF
META.update({"creatorHeart": ("core", "vibeloop8", "normal", [])})   # R72: the post author's like on a comment shows as a heart to all
META.update({"quietHoldDeliver": ("core", "vibeloop8", "normal", ["push"])})   # R72: quiet-hours pushes delivered after the window as one summary   # audit A: Hood rules re-accept, events, reputation
META.update({"vibeLite": ("core", "vibeloop4", "normal", [])})   # Vibe Lite data saver: the app half is vibeloop4's, /me/media-prefs vibeloop8's
META.update({"groupMediaLinks": ("hush", "vibeloop2", "normal", [])})   # R23 (c) member-bound group media links
META.update({"location_consent": ("glow", "vibeloop2", "normal", []), "location_precise": ("glow", "vibeloop2", "normal", ["location_consent"])})   # R144
META.update({"short_id": ("core", "vibeloop2", "normal", []), "short_id_search": ("core", "vibeloop2", "normal", ["short_id"]), "emergency_info": ("hush", "vibeloop2", "normal", [])})   # R138
META.update({"adCallButton": ("core", "vibeloop8", "normal", ["adsManager"])})
META.update({"billPreview": ("core", "vibeloop8", "normal", ["adsManager"])})   # R136 item 4
META.update({"marketingPlans": ("core", "vibeloop8", "normal", [])})   # R136 item 5
META.update({"accessRequests": ("core", "vibeloop8", "normal", ["access_v2"])})   # R136 item 3
META.update({"access_v2": ("core", "vibeloop2", "normal", []), "wallet": ("money", "vibeloop2", "normal", [])})   # R136
META.update({"teamSpaces": ("hush", "vibeloop2", "normal", [])})   # R132 screen 55
META.update({"groupOwnerAccept": ("hush", "vibeloop2", "normal", [])})
META.update({"commentFilters": ("glow", "vibeloop2", "normal", [])})
META.update({"roomTemplates": ("hush", "vibeloop2", "normal", [])})
META.update({"boostSeen": ("glow", "vibeloop2", "normal", [])})
META.update({"soundClips": ("glow", "vibeloop2", "normal", [])})   # Soundlab (ONE LIST 639)
META.update({"motionLibrary": ("glow", "vibeloop3", "normal", ["studioFx"])})   # R132 screen 23
META.update({"studioJobs": ("glow", "vibeloop2", "normal", []), "studioProjects": ("glow", "vibeloop2", "normal", ["studioJobs"]), "studioSmart": ("glow", "vibeloop2", "normal", ["studioProjects"]), "adworks.studioCreatives": ("reach", "vibeloop2", "normal", ["studioJobs"])})   # R132 Studio
META.update({"studioWrite": ("glow", "vibeloop3", "normal", ["aiLabels"])})   # R132 writing help
META.update({"safetyWords": ("core", "vibeloop3", "normal", [])})   # R127
META.update({"safetyRules": ("core", "vibeloop2", "normal", [])})   # R132 safety rules
META.update({"sealedGroups": ("hush", "vibeloop2", "normal", ["sealed"])})   # R23: needs sealed ON too
META.update({"worldWindow": ("glow", "vibeloop4", "normal", [])})   # L484 World Window, OFF
META.update({"vibeSphere": ("glow", "vibeloop8", "privacy", []), "vibeQuest": ("glow", "vibeloop4", "privacy", [])})   # vibeQuest: R167.11, missions (tab vibeloop4) and their check-ins (quest_checkin.py); registered once, here   # R167.2 VibeSphere: one page over Orbit, my Hoods and Place Blinks, OFF
META.update({"vibeBridge": ("glow", "vibeloop8", "normal", [])})   # R167.19 VibeBridge: one hub over jobs, shifts, skill swaps, collab requests, leads, OFF
META.update({"placeBlinks": ("glow", "vibeloop4", "normal", [])})   # L1327 City Blinks, OFF
META.update({"starUnstar": ("hush", "vibeloop4", "normal", [])})   # R72: Unstar from the Star Box, OFF
META.update({"callMissedLabel": ("hush", "vibeloop4", "normal", ["calls"]), "callLogSwipe": ("hush", "vibeloop4", "normal", ["calls"])})   # R72, OFF
META.update({"chatDateChips": ("hush", "vibeloop4", "normal", []), "chatUnreadDivider": ("hush", "vibeloop4", "normal", [])})   # R72, OFF
META.update({"callControlsAutoHide": ("hush", "vibeloop4", "normal", ["calls"]), "callSwipeAnswer": ("hush", "vibeloop4", "normal", ["calls"])})   # R72, OFF
META.update({"expenseSettled": ("hush", "vibeloop4", "normal", [])})   # R72, OFF; needs addons.hush.expenseCards
META.update({"messageInfo": ("hush", "vibeloop2", "normal", [])})   # R114 port: message info
META.update({"notifyLook": ("both", "vibeloop6", "normal", ["push"])})   # notifications look like LoopVib, as people know it
META.update({"pushCounts": ("hush", "vibeloop2", "normal", ["push"])})   # message pushes say how many are waiting
META.update({"phoneColors": ("core", "vibeloop9", "normal", [])})   # curated 060: own colours kept on the phone only
META.update({"remarks": ("core", "vibeloop2", "normal", [])})   # R114 Remarks in /app-config
META.update({"tabEditor": ("core", "vibeloop4", "normal", [])})   # audit 5C tab editor
META.update({"languagePacks": ("core", "vibeloop4", "normal", [])})   # R100 English only until native review
META.update({"whatNext": ("glow", "vibeloop6", "normal", [])})   # audit A/L2 viewer picks what happens next
META.update({"ghostMood": ("hush", "vibeloop6", "normal", [])})   # audit A/MO7 Ghost Mood
META.update({"creatorPassport": ("glow", "vibeloop6", "normal", [])})   # B/60 Creator Passport
META.update({"docPreview": ("hush", "vibeloop6", "normal", [])})   # audit E/077 chat files: what it is before it opens
META.update({"profileSong": ("glow", "vibeloop6", "normal", [])})   # audit A/P4 profile song
META.update({"profileThemes": ("glow", "vibeloop6", "normal", [])})   # audit A/P2 profile looks
META.update({"homeLayout": ("glow", "vibeloop6", "normal", [])})   # audit A/W9 own home page layout
META.update({"amoledTheme": ("core", "vibeloop4", "normal", [])})   # R90 Black (AMOLED) appearance choice
META.update({"skyline": ("core", "vibeloop5", "normal", [])})   # R190 Skyline design: who gets it (person, group, place, rollout) through the usual engine
META.update({"landingSkyline": ("core", "vibeloop2", "normal", ["skyline"])})   # R190: the public website in the Skyline design (owner 12 Dec); OFF by default
META.update({"quizTimer": ("glow", "vibeloop4", "normal", []), "wanderVisited": ("glow", "vibeloop4", "normal", []), "loopStagePill": ("glow", "vibeloop4", "normal", []), "hubTabs": ("core", "vibeloop4", "normal", []), "motionPreview": ("core", "vibeloop4", "normal", []), "settingsReset": ("core", "vibeloop4", "normal", []), "permissionExplain": ("core", "vibeloop4", "normal", []), "saathiSources": ("core", "vibeloop4", "normal", []), "saathiSuggest": ("core", "vibeloop4", "normal", []), "speakUpVoice": ("core", "vibeloop4", "normal", []), "fanTally": ("glow", "vibeloop4", "normal", []), "musicSticker": ("glow", "vibeloop4", "normal", []), "wordCards": ("glow", "vibeloop4", "normal", [])})   # R72 slice 4 parts, OFF
META.update({"viewerSwipeDown": ("hush", "vibeloop4", "normal", []), "searchJump": ("hush", "vibeloop4", "normal", []), "draftLabel": ("hush", "vibeloop4", "normal", [])})   # R72 slice 1 parts, OFF
META.update({"transparencyReport": ("core", "vibeloop6", "normal", [])})   # audit A/L3 public transparency report
META.update({"liveSupport": ("core", "vibeloop6", "normal", [])})   # EM-06-025 live chat with support, in its opening hours
META.update({"supportProblems": ("core", "vibeloop5", "normal", [])})   # R67: repeated support problems become a help article or a staff task
META.update({"emojiSections": ("core", "vibeloop4", "normal", [])})   # R90 reaction picker section chips
META.update({k: ("hush", "vibeloop6", "normal", []) for k in ("unreadBrief", "actionInbox")})   # curated 082 / 090
META.update({k: ("core", "vibeloop6", "normal", []) for k in ("plainMode", "hapticControls")})   # curated 048 / 049
META.update({"fontChoice": ("core", "vibeloop5", "normal", [])})   # owner: user font choice
META.update({"videoControls": ("core", "vibeloop5", "normal", [])})   # owner media spec 3
META.update({"ghostSchedule": ("hush", "vibeloop5", "normal", [])})   # owner row 643
META.update({"callFilters": ("hush", "vibeloop5", "normal", ["calls"])})   # owner row 670
META.update({"groupCallLog": ("hush", "vibeloop6", "normal", ["groupCalls"])})   # group calls in the call list
META.update({"homeDistrict": ("core", "vibeloop5", "normal", [])})   # one's own district
META.update({"watchHistory": ("core", "vibeloop5", "normal", ["library"])})   # the Drops one watched
META.update({"notifTypes": ("core", "vibeloop5", "normal", [])})   # single notifications, one by one
META.update({"adStoryPages": ("glow", "vibeloop3", "normal", ["ads"])})   # story ads of several pages
META.update({"adCards": ("glow", "vibeloop5", "normal", ["ads"])})   # carousel and event ads in the app
META.update({k: ("glow", "vibeloop7", "normal", ["adsManager"]) for k in ("adEnquiries", "adArea")})     # R153
META.update({"adLeadForm": ("glow", "vibeloop5", "normal", ["ads"])})   # lead-form ads: the form in the app
META.update({"importantDigest": ("hush", "vibeloop6", "normal", [])})   # curated 034
META.update({"savedHub": ("core", "vibeloop6", "normal", [])})   # curated 009
META.update({"focusRing": ("core", "vibeloop6", "normal", [])})   # curated 045
META.update({"comfortSync": ("core", "vibeloop6", "normal", [])})   # curated P19
META.update({"prefsBackup": ("core", "vibeloop4", "normal", [])})   # curated 020
META.update({"phonePermissions": ("core", "vibeloop4b", "normal", [])})   # 27 Dec: phone permissions page
META.update({"supportRules": ("core", "vibeloop6", "normal", [])})   # R67 support ticket rules (staff)
META.update({"personBilling": ("money", "vibeloop6", "normal", [])})   # R67 one person's billing (staff)
META.update({"creatorFees": ("money", "vibeloop6", "money", ["money"])})   # R137 creator fees card in Earn
META.update({"creatorTaxDocs": ("money", "vibeloop3", "normal", ["money"])})   # L1417 a creator's yearly (April-March) earnings summary, OFF
META.update({"liveTickets": ("money", "vibeloop3", "money", ["money", "scheduledLive"])})   # L1659/L1497 tickets for a scheduled live, OFF
META.update({"supportReportFile": ("core", "vibeloop4", "normal", [])})   # R67 support report as a file (staff)
META.update({k: ("money", "vibeloop6", "money", ["money"]) for k in ("creatorBooks", "creatorSales")})   # creator's costs and profit / shop links, sessions, shared sales
META.update({"partnerships": ("reach", "vibeloop3", "money", ["adsManager"])})   # paid work between businesses and creators
META.update({"adminFindById": ("core", "vibeloop1", "normal", [])})   # REST_23 P: the admin search bar opens an account or order by its ID (staff)
META.update({"keyNotices": ("core", "vibeloop4", "normal", [])})   # REST_23 K: a notice before the last day of a key (staff)
META.update({"settingsHealth": ("core", "vibeloop6", "normal", [])})   # R67 settings health page (staff)
META.update({"smartFolders": ("hush", "vibeloop7", "normal", [])})   # audit-A H11 smart chat folders
META.update({"smartReplyChoice": ("hush", "vibeloop6", "normal", [])})   # curated 089
META.update({"catchUp": ("glow", "vibeloop7", "normal", [])})   # audit-A G9 catch-up line in Circle
META.update({"tagMemory": ("glow", "vibeloop9", "normal", [])})   # L1633 hashtag memory on the make screen
META.update({"publishBiometric": ("core", "vibeloop9", "security", ["loops"])})   # L1558 biometric before a Loop release
META.update({"commentThreads": ("glow", "vibeloop7", "normal", [])})   # R95 collapsible comment threads
META.update({"mentionSuggest": ("glow", "vibeloop7", "normal", [])})   # R95 @mention suggestions in comments
META.update({"shareProfileCard": ("glow", "vibeloop7", "normal", [])})   # R95 share-profile card
# Keys the app asks for and no server code does: ON today because nothing said OFF. Listed so that staff can switch them.
APP_ONLY_ON = ("chatCopy", "emojiSuggest",   # chatExport left: OFF by default since R21 (config_resolver), until the font pack
               "hopBack", "outbox", "phrasebook", "quickPolish", "slashCommands", "smartChips")
SIDES = ("glow", "hush")
PAIRED = {k for k in NEW_OFF if k != "location"}
PAIR_KEYS = [f"{s}.{k}" for k in sorted(PAIRED) for s in SIDES]   # only narrows its key: no value of its own = the key's value

log = logging.getLogger("vibeloop.features")
_told: set = set()
def _tell(what: str, key):
    """Once per process, the key only: never a person or a stored value."""
    k = (what, str(key)[:60])
    if k not in _told and len(_told) < 500: _told.add(k); log.error("feature switch %s: %s", *k)

def asked(features: dict, key: str, side: str | None = None) -> bool:
    """The one answer for a switch. A key nobody registered is OFF; so is a section nobody knows."""
    if side is not None:
        if side not in SIDES: _tell("unknown section", side); return False
        if key not in PAIRED: _tell("has no switch per section", key); return False
        return asked(features, key) and features.get(f"{side}.{key}") is True
    from .config_resolver import BASE
    if key not in BASE["features"] and key not in V2_SET and key not in PAIR_SET and key not in ALIASES: _tell("asked but not registered", key); return False
    return features.get(key) is True

# Their OFF is the open side: a value, hold, mode or rollout nobody can read must not lift them. Safe search is also out of reach of every hold,
# mode and rollout (minors always have it while staff have it ON); staff's own ON/OFF in the layers decides.
PROTECTS = {"safeSearch", "hoodWatch", "copyrightFlow", "chatLock", "hiddenVault", "wellbeing"}
NEVER_LIFTED = PROTECTED | {"safeSearch"}
STATES = ("draft", "review", "published", "paused", "archived")
HOLD_KINDS = ("emergency", "safety", "legal", "parent")  # V2 §0.5: emergency deny first, then legal/entitlement
MODES = ("on", "off", "read_only", "maintenance")
PLATFORMS = ("android", "ios", "web")
# V2 §0.3 registry (owner 28 Nov, .coord/OWNER_SPEC_V2_FEATURE_REGISTRY.md): F001–F029. New features default OFF.
# Keys that already exist as a working switch are ALIASES (one switch, two names) — "reuse existing equivalent keys".
V2 = {"F001": "glow.discovery.mood", "F002": "glow.discovery.timebox", "F003": "glow.trails", "F004": "glow.local", "F005": "glow.spaces",
      "F006": "glow.pulse", "F007": "glow.passport", "F008": "glow.questions", "F009": "glow.moments", "F010": "glow.digest",
      "F011": "glow.skills", "F012": "glow.requests", "F013": "glow.focus", "F014": "glow.premiere", "F015": "glow.reset",
      "F016": "hush.connect", "F017": "glow.video.long", "F018": "glow.video.short", "F019": "glow.video.live", "F020": "glow.audio",
      "F021": "glow.library", "F022": "glow.download", "F023": "hush.work", "F024": "hush.vault", "F025": "glow.comments",
      "F026": "glow.reactions", "F027": "glow.follow", "F028": "glow.embed", "F029": "glow.remix"}
# The owner's dotted name → the ONE real switch (camelCase, like every other features.* key). Built by vibeloop5 (#349) or
# already existing. A target that isn't on the server yet resolves OFF (fail closed) until its module ships.
ALIASES = {"game_mokshapatam": "game_snakeladder", "batchDrop": "chatMultiSend", "glow.video.live": "live", "glow.follow": "followRequests", "hush.vault": "hiddenVault",          # existing core switches
           "glow.discovery.mood": "moodDiscovery", "glow.discovery.timebox": "timeBox", "glow.trails": "loopTrails",
           "glow.local": "places", "glow.spaces": "towns", "glow.pulse": "loopPulse", "glow.questions": "communityQuestions",
           "glow.moments": "momentCards", "glow.digest": "dailyDigest", "glow.skills": "skillJourney", "glow.requests": "creatorRequests",
           "glow.focus": "focusViewing", "glow.premiere": "communityPremiere", "glow.reset": "discoveryReset",
           "glow.library": "library"}  # F021 (vibeloop5 #371)
V2_KEYS = [k for k in V2.values() if k not in ALIASES]; V2_SET, PAIR_SET = frozenset(V2_KEYS), frozenset(PAIR_KEYS)      # for asked(): called many times a request

def parents(key: str) -> list[str]:
    """glow.discovery.mood → [glow.discovery] (registry keys only); the module switch is checked separately."""
    bits = key.split("."); return [".".join(bits[:i]) for i in range(len(bits) - 1, 1, -1)]

# Switches without a glow./hush. name that belong to one side alone: they go off with that side (what depends on them follows). A switch both
# sides use (liveCamera, push, e2ee ...) is never listed. Calls start over the socket, so the path list in middleware.py can't stop them. Stories and Hoods are not here: their paths are closed there, and deleting one's own (and the public /status/public page) must stay open.
SIDE_KEYS = {"chat": ("calls", "callLinks", "callPlans", "snaps", "publicGroups", "channels"),
             "social": ("publicSite.discover", "publicSite.embed", "glowMessages")}

def module_of(key: str) -> str | None: return "social" if key.startswith("glow.") else "chat" if key.startswith("hush.") else None

def version_lt(a: str, b: str) -> bool:
    def t(v): return tuple(int(x) for x in (v or "0").split(".")[:3] if x.isdigit())
    return t(a) < t(b)
KEY_RE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9]{1,39}(\.[a-z][a-zA-Z0-9]{1,30}){0,3}|game_[a-z0-9]{2,30})$")   # R51: game_<id> switches too
MAX_HISTORY = 20


def _now() -> int: return int(time.time() * 1000)

def registry() -> list[dict]:
    """Every feature key the app knows, typed. Default = BASE value; allowed scopes = the config layer kinds."""
    from .config_resolver import BASE
    out = []
    for fid, k in V2.items():
        if k in ALIASES: continue
        out.append({"key": k, "module": "glow" if k.startswith("glow.") else "hush", "platform": "all", "owner": "", "default": False,
                    "allowed": [True, False], "scopes": ["base", "country", "zone", "slab", "lang"], "dependsOn": parents(k),
                    "sensitivity": "normal", "testId": fid, "aliasOf": None})
    for k in sorted(BASE["features"]):
        mod, owner, sens, deps = META.get(k, ("core", "", "normal", []))
        out.append({"key": k, "module": mod, "platform": "all", "owner": owner, "default": bool(BASE["features"][k]),
                    "allowed": [True, False], "scopes": ["base", "country", "zone", "slab", "lang"],
                    "dependsOn": deps, "sensitivity": sens, "testId": f"FR-{k}",
                    "aliases": [a for a, t in ALIASES.items() if t == k], **({"sides": [f"{s}.{k}" for s in SIDES]} if k in PAIRED else {})})
    return out

def _known() -> set[str]:
    from .config_resolver import BASE
    return set(BASE["features"]) | set(V2_KEYS) | set(PAIR_KEYS)

def _kv(db: Session, key: str) -> dict:
    row = db.get(M.KV, ("appcfg", key)); return dict(row.value) if row and isinstance(row.value, dict) else {}

def _put(db: Session, key: str, value: dict):
    db.merge(M.KV(ns="appcfg", key=key, value=value))
    from .routes_config import bump
    bump(db)

def rollouts(db: Session) -> dict: return _kv(db, "featureRollouts")
def rollouts_locked(db: Session) -> dict:
    """For a change: two staff saving different switches at once must not undo each other (one row holds them all)."""
    from .kvutil import kv_lock
    kv_lock(db, "appcfg", "featureRollouts"); return rollouts(db)
def holds(db: Session) -> dict: return _kv(db, "featureHolds")

def in_cohort(salt: str, key: str, uid: str | None, pct: int) -> bool:
    if pct >= 100: return True
    if not uid or pct <= 0: return False
    return int(hashlib.sha256(f"{salt}:{key}:{uid}".encode()).hexdigest()[:8], 16) % 100 < pct

def only_true(d, known) -> dict:
    return {**{k: False for k in known}, **{k: v is True for k, v in d.items()}} if isinstance(d, dict) else {k: False for k in known}

def _live(r: dict) -> bool:
    """Published or paused; a change waiting for review leaves the published cohort as it is."""
    st = r.get("state")
    if st == "review": st = (r.get("review") or {}).get("from") if isinstance(r.get("review"), dict) else "published"
    return st in ("published", "paused")

def _in(r: dict, key: str, uid: str | None) -> bool:
    pct, salt = r.get("pct"), r.get("salt")
    if isinstance(pct, float) and pct.is_integer(): pct = int(pct)
    if not isinstance(pct, int) or isinstance(pct, bool) or not isinstance(salt, str): _tell("rollout can't be read", key); return False
    if held_out(r, key, uid): return False      # L274: the experiment's holdout never gets it, even at 100% (experiments.py)
    return in_cohort(salt, key, uid, pct)

def where_ok(r: dict, where: dict | None) -> bool:
    """R184: a rollout can name Indian states and cities. Exclusions win. A place nobody knows is outside every named place."""
    states = {s.upper() for s in r.get("states") or []}; cities = set(r.get("cities") or [])
    ex = r.get("exclude") or {}; off_states = {s.upper() for s in ex.get("states") or []}; off_cities = set(ex.get("cities") or [])
    if not (states or cities or off_states or off_cities): return True
    w = where or {}; st, city = str(w.get("state") or "").upper(), str(w.get("city") or "")
    if (st and st in off_states) or (city and city in off_cities): return False
    if not (states or cities): return True
    return bool((st and st in states) or (city and city in cities))

def held_out(r: dict, key: str, uid: str | None) -> bool:
    """A rollout's holdout (0-50 %, its own hash so it doesn't move with pct): these people are kept without the feature to compare."""
    h = r.get("holdout"); return isinstance(h, int) and not isinstance(h, bool) and 0 < h <= 50 and isinstance(r.get("salt"), str) and in_cohort(r["salt"] + ":holdout", key, uid, h)

def apply(features: dict, rolls: dict, hs: dict, uid: str | None, modes: dict | None = None, modules: dict | None = None,
          client: dict | None = None, where: dict | None = None) -> tuple[dict, dict]:
    """Narrow resolved layer values. Returns (features, why) where why[key] says what changed it (for the inspector).
    V2 §0.5 precedence, deny wins: emergency > legal/entitlement > master OFF (mode off / module off / parent off) >
    platform & version > layers (zone > country > base). A child ON never bypasses a parent OFF; unknown V2 keys fail closed."""
    f, why = dict(features), {}
    for k in V2_KEYS: f.setdefault(k, False)          # fail closed: a new feature nobody switched on is OFF
    from .config_resolver import BASE
    for k, v in BASE["features"].items(): f.setdefault(k, v)                      # no layer says anything: the registry's default
    for k in [*BASE["features"], *V2_KEYS, *PAIR_KEYS]:                             # a value nobody can read is OFF (e2ee and Speak Up: their default)
        if k in f and not isinstance(f[k], bool): f[k] = k in PROTECTS or (k in PROTECTED and BASE["features"][k] is True); why[k] = "unreadable"; _tell("value can't be read", k)
    for k in PAIR_KEYS: f.setdefault(k, True)                                       # says nothing = its key decides, at the end
    def rows(d, what):                                                              # a hold, mode or rollout nobody can read closes its key
        out = {}
        for k, v in (d if isinstance(d, dict) else {}).items():
            if k in NEVER_LIFTED: continue
            ok = isinstance(v, dict) and (what != "mode" or v.get("mode") in MODES) and (what != "rollout" or v.get("state") in STATES)
            if ok: out[k] = v
            elif k in PROTECTS: _tell(f"{what} can't be read", k)
            elif f.get(k): f[k] = False; why[k] = f"unreadable {what}"; _tell(f"{what} can't be read", k)
        return out
    hs, rolls, modes = rows(hs, "hold"), rows(rolls, "rollout"), rows(modes, "mode")
    for k in sorted(hs, key=lambda k: HOLD_KINDS.index(hs[k].get("kind")) if hs[k].get("kind") in HOLD_KINDS else 9):
        h = hs[k]
        if k in f and k not in PROTECTED and f[k]: f[k] = False; why[k] = f"hold:{h.get('kind')}"
    for k, md in (modes or {}).items():                # master switch: OFF; READ_ONLY / MAINTENANCE keep the key on (enforced per request)
        if k not in f or k in PROTECTED or not f[k]: continue
        if md.get("mode") == "off": f[k] = False; why[k] = "mode:off"; continue
        c = client or {}
        if md.get("platforms") and c.get("platform") and c["platform"] not in md["platforms"]: f[k] = False; why[k] = f"platform:{c['platform']}"
        elif md.get("minAppVersion") and c.get("version") and version_lt(c["version"], md["minAppVersion"]): f[k] = False; why[k] = f"version<{md['minAppVersion']}"
    for k in V2_KEYS:                                   # module OFF and parent OFF win over a child ON
        if not f.get(k): continue
        mod = module_of(k)
        if mod and modules is not None and mod in modules and modules[mod] is not True: f[k] = False; why[k] = f"module:{mod}:off"; continue
        if any(p in f and not f[p] for p in parents(k)): f[k] = False; why[k] = "parent:" + next(p for p in parents(k) if p in f and not f[p])
    for k, r in rolls.items():
        if k in f and k not in PROTECTED and f[k] and _live(r):
            if not _in(r, k, uid): f[k] = False; why[k] = f"rollout:{r.get('pct')}%"
            elif not where_ok(r, (where or {}).get("place")): f[k] = False; why[k] = "rollout:where"
    for mod, keys in SIDE_KEYS.items():                  # the admin's main switch for a side closes what belongs to that side alone
        if modules is not None and mod in modules and modules[mod] is not True:
            for k in keys:
                if f.get(k) and k not in PROTECTED: f[k] = False; why[k] = f"module:{mod}:off"
    ctx = where or {}
    if ctx.get("emergencyOff"):
        for k in list(f):
            if f[k] and k not in PROTECTED: f[k] = False; why[k] = "emergency"
    from . import location_rules as LR
    for k in list(f):
        if f[k] and k not in PROTECTED and k in (ctx.get("rules") or {}):
            d = LR.decide(ctx["rules"][k], ctx.get("place"))
            if d and not d[0]: f[k] = False; why[k] = f"where:{d[1]}"
    for ev in ctx.get("events") or []:      # L1533 a running safety event: off for a person whose place it names
        d = LR.decide(ev["rule"], ctx.get("place"))
        if d and not d[0]:
            for k in (list(f) if ev["keys"] == ["*"] else ev["keys"]):
                if f.get(k) and k not in PROTECTED and not LR.never_off(k): f[k] = False; why[k] = f"event:{ev['name']}"
    changed = True
    while changed:  # parents again (a rollout or dependency may have switched one off) and dependencies, to a fixed point (chains like cutroomMix → videoRender)
        changed = False
        for k in V2_KEYS:
            off = next((p for p in parents(k) if p in f and not f[p]), None) if f.get(k) else None
            if off: f[k] = False; why[k] = f"parent:{off}"; changed = True
        for k, (_, _, _, deps) in META.items():
            if f.get(k) and any(f.get(d) is False for d in deps): f[k] = False; why[k] = "dependency:" + ",".join(d for d in deps if f.get(d) is False); changed = True
    for k in PAIR_KEYS:                                 # narrows only: the section's own switch, the section itself, the key
        side, key = k.split(".", 1)
        if not f.get(key): f[k] = False; why.setdefault(k, f"key:{key}:off")
        elif modules is not None and module_of(k) in modules and modules[module_of(k)] is not True: f[k] = False; why[k] = f"module:{module_of(k)}:off"
        else: f[k] = f.get(k, True) is True
    for a, t in ALIASES.items(): f[a] = bool(f.get(t))  # one switch, two names
    return f, why

def modes_out(modes: dict, f: dict) -> dict:
    """Non-ON modes the app should honour (read-only / maintenance banners), for keys that are on."""
    return {k: m["mode"] for k, m in (modes if isinstance(modes, dict) else {}).items() if isinstance(m, dict) and m.get("mode") in ("read_only", "maintenance") and f.get(k)}


# ---------------------------------------------------------------- admin API

def _key(key: str) -> str:
    if not KEY_RE.match(key) or key not in _known(): raise HTTPException(404, "Unknown feature key")
    return key

def _reason(b: dict) -> str:
    r = str(b.get("reason") or "").strip()
    if not 5 <= len(r) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    return r

WHERE_KEYS = ("states", "cities", "exclude")

def restore_places(r: dict, snap: dict) -> None:
    for k in WHERE_KEYS:
        if k in snap: r[k] = snap[k]
        else: r.pop(k, None)

def _snap(r: dict) -> dict: return {k: r[k] for k in ("pct", "holdout", *WHERE_KEYS, "version", "publishedBy", "publishedAt") if k in r}

@router.get("/admin/features/registry")
def get_registry(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import config_resolver as R
    base = R.resolve(db, None)["features"]
    rs, hs = rollouts(db), holds(db)
    return [{**e, "baseValue": base.get(e["key"]), "rollout": rs.get(e["key"]), "hold": hs.get(e["key"])} for e in registry()]

@router.get("/admin/features/inspect")
def inspect(uid: str | None = None, country: str | None = None, lang: str | None = None, platform: str | None = None, appVersion: str | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Effective-config inspector: the value one viewer gets for each key and what decided it."""
    from . import config_resolver as R
    u = db.get(M.User, uid) if uid else None
    if uid and not u: raise HTTPException(404, "No such user")
    layered = R.resolve(db, u, country=country, lang=lang, narrow=False)
    from .feature_center import narrow; CLIENT.set(None)      # the platform asked about, not the admin's own
    layered = narrow(db, layered, _kv(db, "featureRules"), u, {"platform": platform, "version": appVersion} if platform or appVersion else None, legacy=_kv(db, "featureUserToggle"))
    rolls = rollouts(db)
    eff, why = apply(layered["features"], rolls, holds(db), u.id if u else None, modes(db), layered.get("modules") or {},
                     {"platform": platform, "version": appVersion} if platform or appVersion else None, where_for(db, u, rolls))
    return {"resolvedFor": layered["resolvedFor"], "features": {k: {"value": v, "layers": layered["features"].get(k), "decidedBy": why.get(k, "alias:" + ALIASES[k] if k in ALIASES else "layers" if k in layered["features"] else "default-off")}
                         for k, v in eff.items()}, "modes": modes_out(modes(db), eff)}

@router.put("/admin/features/rollouts/{key}")
def draft(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key)
    if key in NEVER_LIFTED: raise HTTPException(400, "This feature is protected and cannot be rolled out partially")
    pct = b.get("pct")
    if not isinstance(pct, int) or isinstance(pct, bool) or not 0 <= pct <= 100: raise HTTPException(422, "pct must be a whole number 0–100")
    w = _where_in(db, b)      # before the lock: seeding the location tables commits
    reason = _reason(b); rs = rollouts_locked(db); cur = rs.get(key) or {}
    if cur.get("state") == "review": raise HTTPException(409, "A change is waiting for review; approve or withdraw it first")
    pend = {"pct": pct, "by": a.id, "reason": reason, "at": _now()}
    if w is not None: pend["where"] = w
    nxt = {**cur, "salt": cur.get("salt") or secrets.token_hex(8), "state": "draft" if cur.get("state") not in ("published", "paused") else cur["state"], "pending": pend}
    nxt.setdefault("pct", 0); nxt.setdefault("version", 0); nxt.setdefault("history", [])
    rs[key] = nxt; _put(db, "featureRollouts", rs); audit(db, a.id, "feature.rollout.draft", f"{key} → {pct}% ({reason}){_where_text(pend)}"); db.commit()
    return nxt

def _where_in(db: Session, b: dict) -> dict | None:
    """R184 places from the admin: states are Indian state codes, cities are district names. Sending any of the keys replaces all three."""
    if not any(k in b for k in (*WHERE_KEYS, "exclude")): return None
    from .geo_india import GeoState, ensure_seed
    ensure_seed(db)
    def names(v, n: int) -> list[str]:
        if v is None: return []
        if not isinstance(v, list) or len(v) > n or not all(isinstance(x, str) for x in v): raise HTTPException(422, "Places must be a list of names or codes")
        return [x.strip()[:90] for x in v if x.strip()]
    ex = b.get("exclude") or {}
    if not isinstance(ex, dict): raise HTTPException(422, "exclude must be an object with states and cities")
    def city(x: str) -> str:
        from .geo_india import GeoDistrict, slug
        st, sep, name = x.partition(":"); st = st.strip().upper(); did = f"{st}:{slug(name)}" if sep else ""
        d = db.get(GeoDistrict, did) if did else None
        if not d or d.state_code != st: raise HTTPException(422, f"Unknown city {x!r}: write it as STATE:District, e.g. KA:Mysuru")
        return d.id
    out = {"states": [s.upper() for s in names(b.get("states"), 40)], "cities": [city(x) for x in names(b.get("cities"), 200)],
           "exclude": {"states": [s.upper() for s in names(ex.get("states"), 40)], "cities": [city(x) for x in names(ex.get("cities"), 200)]}}
    for s in out["states"] + out["exclude"]["states"]:
        if not db.get(GeoState, s): raise HTTPException(422, f"Unknown state code {s}")
    return out

def _where_text(p: dict) -> str:
    w = p.get("where")
    if not w: return ""
    ex = w.get("exclude") or {}
    inc = ",".join(w.get("states") or []) or "-"
    cities = ",".join(w.get("cities") or []) or "-"
    off = ",".join((ex.get("states") or []) + (ex.get("cities") or [])) or "-"
    return f" · where: states {inc}, cities {cities}, exclude {off}"

def where_for(db: Session, u, rolls: dict, raw: dict | None = None) -> dict:
    """What apply() needs about the person's place: the place itself (looked up only when a live rollout or a location rule can use it;
    no GPS), the location rules and the emergency switch. Cached once per request on the user object."""
    from . import location_rules as LR
    cached = getattr(u, "_where_ctx", None) if u is not None else None
    if cached is not None: return cached
    ld = LR.load(db, raw)      # raw: the row as resolve() already holds it (cached with the config); None reads it
    names = any(r.get("states") or r.get("cities") or (r.get("exclude") or {}).get("states") or (r.get("exclude") or {}).get("cities") for r in rolls.values())
    place = None
    if u is not None and (names or LR.any_rules(ld)):
        from .geo_india import where_of
        place = where_of(db, u)
    ctx = {"place": place, "rules": ld["rules"], "emergencyOff": ld["emergencyOff"], "events": ld["events"]}
    if u is not None: u._where_ctx = ctx
    return ctx

def _transition(db, a, key, b, allowed_from, fn, action):
    key = _key(key); reason = _reason(b); rs = rollouts_locked(db); r = rs.get(key)
    from .settings_guard import money_key, protect_key
    if action != "pause": money_key(db, a, key); protect_key(db, a, key)      # a wider rollout can let money reach more people, a narrower one takes a protection away
    if not r: raise HTTPException(404, "No rollout for this feature")
    if r.get("state") not in allowed_from: raise HTTPException(409, f"Not allowed from state {r.get('state')}")
    fn(r, a, reason); rs[key] = r; _put(db, "featureRollouts", rs)
    audit(db, a.id, f"feature.rollout.{action}", f"{key} v{r.get('version')} {r.get('pct')}% {r.get('state')} ({reason}){_where_text({'where': {k: r[k] for k in WHERE_KEYS if k in r}} if any(k in r for k in WHERE_KEYS) else {})}"); db.commit()
    return r

@router.post("/admin/features/rollouts/{key}/submit")
def submit(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason):
        if not r.get("pending"): raise HTTPException(409, "Nothing to submit")
        r["review"] = {"from": r["state"], "by": a.id, "at": _now()}; r["state"] = "review"
    return _transition(db, a, key, b, ("draft", "published", "paused"), fn, "submit")

@router.post("/admin/features/rollouts/{key}/withdraw")
def withdraw(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason): r["state"] = r.pop("review", {}).get("from", "draft")
    return _transition(db, a, key, b, ("review",), fn, "withdraw")

@router.post("/admin/features/rollouts/{key}/publish")
def publish(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    def fn(r, a, reason):
        p = r.get("pending") or {}
        if p.get("by") == a.id: raise HTTPException(403, "A second staff member must approve this rollout")
        if r.get("version"): r["history"] = ([_snap(r)] + r.get("history", []))[:MAX_HISTORY]
        r.update(pct=p["pct"], version=r.get("version", 0) + 1, publishedBy=a.id, publishedAt=_now(), state="published")
        if "holdout" in p: r["holdout"] = p["holdout"]      # L274: a holdout goes the same way as pct (second person, money and protection guards)
        if "where" in p: r.update(p["where"])               # R184: the places go the same way
        r.pop("pending", None); r.pop("review", None)
    return _transition(db, a, key, b, ("review",), fn, "publish")

@router.post("/admin/features/rollouts/{key}/pause")
def pause(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Pause: the cohort stays where it is (no further widening) until resumed."""
    return _transition(db, a, key, b, ("published",), lambda r, a, why: r.update(state="paused"), "pause")

@router.post("/admin/features/rollouts/{key}/resume")
def resume(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("paused",), lambda r, a, why: r.update(state="published"), "resume")

@router.post("/admin/features/rollouts/{key}/archive")
def archive(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Archive: the rollout stops narrowing; the key is whatever the layers say. So it can reach everybody: the one who published a part doesn't do it alone."""
    def fn(r, a, reason):
        if r["state"] != "draft" and r.get("pct", 100) < 100 and r.get("publishedBy") == a.id and a.role != "owner": raise HTTPException(403, "A second staff member must archive this rollout: it would reach everybody")
        r.update(state="archived"); r.pop("pending", None)
    return _transition(db, a, key, b, ("draft", "published", "paused"), fn, "archive")

@router.post("/admin/features/rollouts/{key}/restore")
def restore(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("archived",), lambda r, a, why: r.update(state="draft"), "restore")

@router.post("/admin/features/rollouts/{key}/mark-good")
def mark_good(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _transition(db, a, key, b, ("published", "paused"), lambda r, a, why: r.update(lastKnownGood=_snap(r)), "mark-good")

@router.post("/admin/features/rollouts/{key}/rollback")
def rollback(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """to = "previous" (default) or "good" (last known good). Rollback is a safety action: one person, audited."""
    to = b.get("to", "previous")
    if to not in ("previous", "good"): raise HTTPException(422, "to must be previous or good")
    def fn(r, a, reason):
        tgt = r.get("lastKnownGood") if to == "good" else (r.get("history") or [None])[0]
        if not tgt: raise HTTPException(409, "No last-known-good version" if to == "good" else "No earlier version to roll back to")
        r["history"] = ([_snap(r)] + [h for h in r.get("history", []) if h is not tgt])[:MAX_HISTORY]
        r.update(pct=tgt["pct"], version=r["version"] + 1, publishedBy=a.id, publishedAt=_now(), state="published", rolledBackTo=tgt.get("version"))
        restore_places(r, tgt)
    return _transition(db, a, key, b, ("published", "paused"), fn, "rollback")

@router.put("/admin/features/holds/{key}")
def put_hold(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key)
    if key in NEVER_LIFTED: raise HTTPException(400, "This feature is protected and cannot be held off")
    if b.get("kind") not in HOLD_KINDS: raise HTTPException(422, "kind must be safety, legal or parent")
    from .settings_guard import protect_key; protect_key(db, a, key)
    reason = _reason(b); hs = holds(db); before = hs.get(key); hs[key] = {"kind": b["kind"], "reason": reason, "by": a.id, "at": _now()}
    _put(db, "featureHolds", hs); log_change(db, key, "hold", before, hs[key], a, reason); audit(db, a.id, "feature.hold", f"{key} {b['kind']} ({reason})"); db.commit()
    return hs[key]

@router.delete("/admin/features/holds/{key}")
def drop_hold(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key); reason = _reason(b); hs = holds(db)
    from .settings_guard import money_key; money_key(db, a, key)
    if key not in hs: raise HTTPException(404, "No hold on this feature")
    from . import makerchecker as MC
    if hs[key].get("kind") in ("safety", "legal") and (g := MC.stop_off(db, a, "feature.hold_release", {"key": key, "reason": reason}, f"end the {hs[key]['kind']} hold on {key}: {reason}")): return g
    before = hs.pop(key); _put(db, "featureHolds", hs); log_change(db, key, "hold", before, None, a, reason); audit(db, a.id, "feature.hold.release", f"{key} ({reason})"); db.commit()
    return {"ok": True}

from . import makerchecker as _MC  # noqa: E402
_MC.register("feature.hold_release")(lambda db, p, ap: drop_hold(p["key"], {"reason": p["reason"]}, ap, db))


# ---------------------------------------------------------------- V2 §0.5 modes (ON / OFF / READ_ONLY / MAINTENANCE)
# A platform or version limit is a display setting: a client that doesn't say what it is isn't limited, and most server gates
# (realtime.feature) don't look at the client at all. So keys that guard money, privacy or safety can't carry one.
NO_CLIENT_LIMIT = {"sealed", "readReceipts", "followRequests", "safeSearch", "saathiVoice", "snaps", "fadeChat", "chatMedia", "calls", "groupCalls", "callLinks",
                   "hoodWatch", "watchEvents", "qrTokens", "moodCircle", "moodMedia", "orbit", "places", "lifeReel", "broadcastChannels", "personas",
                   "hiddenVault", "storyViewers", "copyrightFlow", "voiceNotes", "push", "leadForms", "store", "shoppingTags", "money", "subscriptions", "tips", "payouts", "ads"} | set(NEW_OFF) | set(PAIR_KEYS)

def modes(db: Session) -> dict: return _kv(db, "featureModes")

def _check_mode(key: str, md, pl, mv):
    """The one set of rules for a mode, used when it is set and when a history entry is put back (vibeloop2 MED)."""
    if md not in MODES: raise HTTPException(422, "mode must be on, off, read_only or maintenance")
    if key in NEVER_LIFTED and md != "on": raise HTTPException(400, "This feature is protected and cannot be switched off or limited")
    if pl is not None and (not isinstance(pl, list) or not pl or any(x not in PLATFORMS for x in pl)): raise HTTPException(422, "platforms: android, ios, web")
    if (pl is not None or mv is not None) and (key in NO_CLIENT_LIMIT or ALIASES.get(key) in NO_CLIENT_LIMIT or key in PROTECTED):
        raise HTTPException(422, "This feature guards money, privacy or safety, so it can't have a platform or version limit. Use OFF or a hold.")
    if mv is not None and (not isinstance(mv, str) or not re.fullmatch(r"\d{1,3}(\.\d{1,3}){0,2}", mv)): raise HTTPException(422, "minAppVersion like 1.4.0")

@router.get("/admin/features/modes")
def get_modes(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return modes(db)

@router.put("/admin/features/modes/{key}")
def put_mode(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """mode on = the layers decide; off = master OFF everywhere; read_only = reads keep working, writes 423;
    maintenance = the feature answers 503 with a notice. Optional platforms [android|ios|web] and minAppVersion."""
    out = _set_mode(db, _key(key), b.get("mode"), b.get("platforms"), b.get("minAppVersion"), a, _reason(b)); db.commit()
    return out

def _set_mode(db: Session, key: str, md, pl, mv, a: M.User, reason: str) -> dict:
    from .settings_guard import money_key, protect_key
    if md != "off": money_key(db, a, key)      # anybody may stop it; letting it run again is for finance
    if md != "on" or pl or mv: protect_key(db, a, key)      # what protects people is the other way round
    _check_mode(key, md, pl, mv)
    ms = modes(db); prev = ms.get(key)
    if md == "on" and not pl and not mv: ms.pop(key, None)
    else: ms[key] = {"mode": md, **({"platforms": pl} if pl else {}), **({"minAppVersion": mv} if mv else {}), "reason": reason, "by": a.id, "at": _now(),
                     "previous": {k: v for k, v in (prev or {}).items() if k != "previous"} or None}
    _put(db, "featureModes", ms); log_change(db, key, "mode", {k: v for k, v in (prev or {}).items() if k != "previous"} or None,
                                             {k: v for k, v in (ms.get(key) or {}).items() if k != "previous"} or None, a, reason)
    audit(db, a.id, "feature.mode", f"{key} → {md} {pl or ''} {mv or ''} ({reason})"[:300])
    return ms.get(key) or {"mode": "on"}

BULK_MAX = 100

@router.post("/admin/features/bulk")
def bulk_mode(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """R67: many switches at once, all or none. off = master OFF for everyone; on = lifts that OFF, so the layers decide again (it never turns on
    what is OFF by default). Each switch keeps its platform and version limits, its own history entry and its own audit row."""
    reason = _reason(b); md, keys = b.get("mode"), b.get("keys")
    if md not in ("on", "off"): raise HTTPException(422, "mode must be on or off")
    if not isinstance(keys, list) or not keys or any(not isinstance(k, str) for k in keys): raise HTTPException(422, "keys must be a list of switches")
    keys = list(dict.fromkeys(_key(k) for k in keys))
    if len(keys) > BULK_MAX: raise HTTPException(422, f"At most {BULK_MAX} switches at once")
    if md == "off" and (stuck := [k for k in keys if k in NEVER_LIFTED]): raise HTTPException(400, f"Protected, can't be switched off: {', '.join(stuck)}")
    changed = []
    for k in keys:
        if md == "off" and k == "safeCircle": continue      # safety is switched off alone, never among others (R152)
        cur = modes(db).get(k) or {"mode": "on"}
        if cur["mode"] == md or (md == "on" and cur["mode"] != "off"): continue      # read only and maintenance are lifted one by one
        _set_mode(db, k, md, cur.get("platforms"), cur.get("minAppVersion"), a, reason); db.flush(); changed.append(k)      # flush: the next switch reads what this one wrote
    db.commit()
    return {"changed": changed, "unchanged": [k for k in keys if k not in changed]}


# ---------------------------------------------------------------- R44 switch desk: one page per switch (vibeloop5)
# Every change to a switch's mode, hold or "the person may toggle it" is kept with who, when, why, before and after (the last
# HISTORY_PER_KEY per key), and any of them can be put back. The layers (base → … → lang) keep their own versioned history
# (routes_config /admin/config/{layer}/history and /rollback); this covers what sits on top of them.
HISTORY_PER_KEY = 50
KINDS = {"mode": "featureModes", "hold": "featureHolds", "userToggle": "featureUserToggle"}

def history(db: Session) -> dict: return _kv(db, "featureHistory")

def log_change(db: Session, key: str, kind: str, before, after, a: M.User, reason: str):
    h = history(db); rows = list(h.get(key) or [])
    rows.insert(0, {"kind": kind, "before": before, "after": after, "by": a.id, "byHandle": a.handle, "at": _now(), "reason": reason})
    h[key] = rows[:HISTORY_PER_KEY]; _put(db, "featureHistory", h)

def user_toggles(db: Session) -> dict: return _kv(db, "featureUserToggle")

def user_may_toggle(db: Session, key: str) -> bool:
    """R44/AD7: a person gets their own switch for a feature only where the admin allows it: the feature_center rule's userOff
    (one source; the old featureUserToggle store is read as it until the key is next written). Add-ons: yes unless a rule says no."""
    from . import feature_center as FC
    return key in FC.ids() and FC.may_switch_off(key, FC.rules_of(db).get(key, {}))

@router.put("/admin/features/user-toggle/{key}")
def put_user_toggle(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    key = _key(key); reason = _reason(b); allowed = b.get("allowed")
    if not isinstance(allowed, bool): raise HTTPException(422, "allowed must be true or false")
    _set_toggle(db, key, allowed, a, reason)
    audit(db, a.id, "feature.user_toggle", f"{key} → {'allowed' if allowed else 'not allowed'} ({reason})"[:300]); db.commit()
    return {"key": key, "allowed": allowed}

def _set_toggle(db: Session, key: str, allowed: bool, a: M.User, reason: str, why: str | None = None):
    """AD7: writes the feature_center rule's userOff (the one source; commits) and keeps the Switch Desk history."""
    from . import feature_center as FC
    before = {"allowed": True} if user_may_toggle(db, key) else None
    log_change(db, key, "userToggle", before, {"allowed": True, "by": a.id, "at": _now()} if allowed else None, a, why or reason)
    FC.set_user_off(db, a, key, allowed, reason)

@router.get("/admin/features/switch/{key}")
def switch_view(key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Everything about one switch on one page: what it is, its master default, its Hush/Glow sides, mode and platforms, hold,
    rollout, whether people may toggle it, and its change history."""
    key = _key(key)
    from .config_resolver import BASE
    reg = next((r for r in registry() if r["key"] == key), {"key": key})
    sides = {s: f"{s}.{key}" for s in SIDES if f"{s}.{key}" in _known()}
    return {"key": key, "registry": reg, "default": bool(BASE["features"].get(key, False)), "protected": key in NEVER_LIFTED,
            "clientLimitAllowed": not (key in NO_CLIENT_LIMIT or ALIASES.get(key) in NO_CLIENT_LIMIT or key in PROTECTED),
            "sides": sides, "mode": modes(db).get(key) or {"mode": "on"}, "sideModes": {s: modes(db).get(k) or {"mode": "on"} for s, k in sides.items()},
            "hold": holds(db).get(key), "rollout": rollouts(db).get(key), "userToggle": user_may_toggle(db, key),
            "history": history(db).get(key, []), **_around(db, key)}

def _around(db: Session, key: str) -> dict:
    """What this feature needs that is OFF, and what is ON now and stops with it. As for everybody: the base layer, holds and modes (no zone, role or rollout)."""
    from .config_resolver import BASE, layers
    f = {**BASE["features"], **((layers(db).get("base") or {}).get("features") or {})}; hs, ms = holds(db), modes(db)
    on = lambda k, seen=(): k in seen or bool(f.get(k)) and k not in hs and (ms.get(k) or {}).get("mode") != "off" and all(on(d, (*seen, k)) for d in META.get(k, ("", "", "", []))[3])  # noqa: E731
    stops, more = set(), {key}
    while more: more = {k for k, m in META.items() if more & set(m[3])} - stops - {key}; stops |= more
    return {"needsOff": [d for d in META.get(key, ("", "", "", []))[3] if not on(d)], "stopsWithIt": sorted(k for k in stops if on(k))}

@router.post("/admin/features/history/{key}/rollback")
def rollback_change(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Put back what one history entry changed (its "before"). The putting back is itself a new history entry."""
    key = _key(key); reason = _reason(b); rows = history(db).get(key) or []
    from .settings_guard import money_key, protect_key; money_key(db, a, key); protect_key(db, a, key)
    i = b.get("index")
    if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(rows): raise HTTPException(422, "index must name a history entry")
    e = rows[i]
    if b.get("at") is not None and b["at"] != e["at"]: raise HTTPException(409, "Somebody changed this feature meanwhile. Load the page again and choose once more")
    store = KINDS[e["kind"]]; cur = _kv(db, store); now = cur.get(key)
    if e["kind"] == "hold" and now and a.role != "owner": raise HTTPException(403, "End or change the hold itself: that needs the owner or two people")
    bf = e["before"] or {}
    if e["kind"] == "hold" and e["before"]:   # the same rules as setting it now, not as they were then
        if key in NEVER_LIFTED: raise HTTPException(400, "This feature is protected and cannot be held off")
        if bf.get("kind") not in HOLD_KINDS: raise HTTPException(422, "kind must be safety, legal or parent")
    if e["kind"] == "mode" and e["before"]: _check_mode(key, bf.get("mode"), bf.get("platforms"), bf.get("minAppVersion"))
    if e["kind"] == "userToggle" and e["before"] and not isinstance(bf.get("allowed"), bool): raise HTTPException(422, "allowed must be true or false")
    if e["kind"] == "userToggle":      # AD7: into the rule's userOff, not the old store
        _set_toggle(db, key, bf.get("allowed") is True, a, reason, f"rollback of {e['at']}: {reason}")
        audit(db, a.id, "feature.rollback_change", f"{key} {e['kind']} to before {e['at']} ({reason})"[:300]); db.commit()
        return switch_view(key, a, db)
    if e["before"] is None: cur.pop(key, None)
    else: cur[key] = {**e["before"], "by": a.id, "at": _now(), **({"reason": reason} if e["kind"] != "userToggle" else {})}
    _put(db, store, cur); log_change(db, key, e["kind"], now, cur.get(key), a, f"rollback of {e['at']}: {reason}")
    audit(db, a.id, "feature.rollback_change", f"{key} {e['kind']} to before {e['at']} ({reason})"[:300]); db.commit()
    return switch_view(key, a, db)
# Places keys that had no META (vibeloop7's admin-switch audit, 5 Dec; tab vibeloop4's places lane). Defaults unchanged; dependsOn only where the
# key means nothing without the other (orbitPrecise without Orbit), so no switch changes state.
META.update({"places": ("glow", "vibeloop4", "privacy", []), "towns": ("glow", "vibeloop4", "normal", []), "hoodWatch": ("glow", "vibeloop4", "safety", []),
             "locationDiscovery": ("glow", "vibeloop4", "privacy", []), "orbitPrecise": ("glow", "vibeloop4", "privacy", ["orbit"]),
             "sfLocation": ("glow", "vibeloop4", "privacy", []), "sfAutoLocation": ("glow", "vibeloop4", "privacy", [])})
from .next_phase import IDEAS as _NP0, IDEAS_VL6 as _NP6, NEEDS as _NPN; _NP = _NP0 + _NP6   # next phase (owner 21 Dec), all OFF; money ones carry sensitivity "money"
META.update({k: (mod, lane, "money" if k in ("splitBill", "groupBuy") else "normal", _NPN.get(k, [])) for _, k, mod, lane, _x in _NP if k and k not in META})
META.update({"postLinks": ("glow", "vibeloop3", "normal", []), "inAppBrowser": ("core", "vibeloop3", "normal", [])})   # owner 21 Dec, OFF
from .ideas26 import META_ROWS as _I26; META.update({k: v for k, v in _I26.items() if k not in META})   # owner yes 26 Dec: 21 features, all OFF
from .social_engines import META_ROWS as _SE; META.update({k: v for k, v in _SE.items() if k not in META})   # owner 26 Dec: 36 engines, 30 lenses, 30 filters, all OFF
from .engines26 import META_ROWS as _E26; META.update({k: v for k, v in _E26.items() if k not in META})   # owner yes 26 Dec: new engines, all OFF
from .handy_keys import META_ROWS as _HM; META.update({k: v for k, v in _HM.items() if k not in META})   # Handy answers, owner yes 26 Dec: 25 switches, all OFF
from .engines27 import META_ROWS as _E27; META.update({k: v for k, v in _E27.items() if k not in META})   # owner 26 Dec: the live engines, all OFF
from .avatar_keys import META_ROWS as _MA; META.update(_MA)   # owner 26 Dec: my own avatar, OFF
from .me3d_keys import META_ROWS as _M3; META.update({k: v for k, v in _M3.items() if k not in META})   # owner 27 Dec: my 3D person, OFF
from .avatar_use_keys import META_ROWS as _MU; META.update(_MU)   # and what is made with it, OFF
