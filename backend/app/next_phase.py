"""Next phase (owner yes 21 Dec 2026, canvas FmmhfJ1nhCCRp963oDfkkU): the 60 ideas, NEXT release only, every switch OFF.
Pure data, no imports, so config_resolver and feature_registry can both read it.
An idea that an existing module already covers gets NO new switch: it names the module it extends (no duplicates).
Admin control is the existing Feature Center (on/off, per person, per state/zone/city, % rollout, holds, rollback);
RAJI 1.0 may only SUGGEST these (rji_suggest=True), never switch one on.
(n, key or None, module, lane, extends)"""
IDEAS = [
    (1, None, "glow", "vibeloop3", "Studio cover picker (coverAt) + Talk Card caption + Magic filters; no made-up AI pick"), (2, "mapMemories", "glow", "vibeloop3", ""), (3, None, "glow", "vibeloop3", "hushToGlow #368"),
    (4, None, "ads", "vibeloop4", "marketing_plus.py advice (mkRaji): RAJI's suggestions from the campaign's own numbers"), (5, None, "glow", "vibeloop3", "Social OpenMapTag -> CityMap at the post place (shops near it)"), (6, None, "party", "vibeloop7", "clear_sound.py"),
    (7, None, "core", "vibeloop3", "low_battery.py"), (8, None, "glow", "vibeloop3", "vibe_capsule.py + vibe_capsule_place.py"), (9, None, "glow", "vibeloop3", "user_app FEED_TABS mood"),
    (10, None, "glow", "vibeloop3", "VoiceBits TalkCardButton in Studio caption"), (11, None, "rji", "vibeloop10", "rji_assist.py reply (rjiAssist)"), (12, "tripStory", "glow", "vibeloop3", ""),
    (13, "familyCircle", "hush", "vibeloop6", ""), (14, None, "ads", "vibeloop4", "spark_boost.py: Boost on one's own post, with its own page and its own on and off"), (15, "shopCounter", "hush", "vibeloop8", ""),
    (16, None, "money", "vibeloop7", "NOT BUILT: a tip starts on a profile, never on a post, so there is nothing to share yet; a store product is shared by ledger.collab_parts"), (17, None, "glow", "vibeloop3", "regional_trends.py"), (18, None, "admin", "vibeloop3", "feature_registry.py"),
    (19, "healthBoard", "admin", "vibeloop3", ""), (20, None, "rji", "vibeloop10", "my_day.py planner (myDayPlanner)"), (21, "billReader", "rji", "vibeloop10", ""),
    (22, None, "party", "vibeloop10", "routes_micro.py quiz"), (23, None, "rji", "vibeloop10", "rji_translate.py (rjiTranslate)"), (24, "walkUnlock", "map", "vibeloop3", ""),
    (25, None, "map", "vibeloop3", "dropped: owner OK 21 Dec, no free route engine"), (26, None, "map", "vibeloop3", "place_blinks.py (placeBlinks)"), (27, None, "hush", "vibeloop3", "lostFound"),
    (28, "splitBill", "money", "vibeloop4", ""), (29, None, "hush", "vibeloop6", "live_location.py"), (30, "callBoard", "hush", "vibeloop6", ""),
    (31, "multiStop", "lift", "vibeloop8", ""), (32, "groupBuy", "money", "vibeloop8", ""), (33, None, "shop", "vibeloop8", "trust_score.py"),
    (34, None, "glow", "vibeloop7", "remix"), (35, None, "glow", "vibeloop7", "3D story maker"), (36, "creatorMap", "glow", "vibeloop7", ""),
    (37, "footfallAds", "ads", "vibeloop4", ""), (38, "weatherAds", "ads", "vibeloop4", ""), (39, "budgetGuard", "ads", "vibeloop4", ""),
    (40, None, "admin", "vibeloop3", "access_v2 allow list (feature_center.lifts: a beta for one person)"), (41, "abuseRadar", "admin", "vibeloop3", ""), (42, None, "glow", "vibeloop3", "regional_trends.py worldWindow"),
    (43, "festivalCalendar", "glow", "vibeloop6", ""), (44, "festivalBooster", "ads", "vibeloop4", ""), (45, "motherTongue", "core", "vibeloop6", ""),
    (46, "stateLeague", "glow", "vibeloop4", ""), (47, None, "map", "vibeloop6", "all_business.py (businessList): small shops of the open map, free, and 'this is my business'"), (48, None, "shop", "vibeloop8", "trust_score.py"),
    (49, "matchRooms", "party", "vibeloop6", ""), (50, "examMode", "glow", "vibeloop6", ""), (51, "monsoonAlerts", "map", "vibeloop3", ""),
    (52, None, "map", "vibeloop3", "glow_trails.py"), (53, "regionalAdPacks", "ads", "vibeloop4", ""), (54, "electionSafe", "ads", "vibeloop4", ""),
    (55, None, "hush", "vibeloop6", "campus_buzz.py"), (56, "farmerMap", "map", "vibeloop6", ""), (57, "statePages", "landing", "vibeloop9", ""),
    (58, "districtInvites", "glow", "vibeloop9", ""), (59, "kiranaCatalogue", "shop", "vibeloop8", ""), (60, "partyKaraoke", "party", "vibeloop7", ""),
]
# vl6 preview ideas (owner yes 21 Dec via vibeloop1, page DKUGhKpFVNdGVSPUrGXU3t): only the ones no module covers yet get a key.
IDEAS_VL6 = [("b11", "callAgenda", "hush", "vibeloop6", ""), ("b23", "partyBreak", "party", "vibeloop6", ""), ("b24", "partyHighlights", "party", "vibeloop6", "")]
NEW_KEYS = [k for _, k, *_ in IDEAS + IDEAS_VL6 if k]
NEEDS = {"kiranaCatalogue": ["shop"], "groupBuy": ["shop"], "shopCounter": ["shop"], "multiStop": ["shop", "lift"]}   # what a switch stands on, said on the admin page (27 Dec: these four were closed without the Shop, and nothing said so)
MONEY = {"splitBill", "groupBuy"}   # also need the payments switch; nothing moves money until the owner says so
