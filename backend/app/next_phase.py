"""Next phase (owner yes 21 Dec 2026, canvas FmmhfJ1nhCCRp963oDfkkU): the 60 ideas, NEXT release only, every switch OFF.
Pure data, no imports, so config_resolver and feature_registry can both read it.
An idea that an existing module already covers gets NO new switch: it names the module it extends (no duplicates).
Admin control is the existing Feature Center (on/off, per person, per state/zone/city, % rollout, holds, rollback);
RAJI 1.0 may only SUGGEST these (rji_suggest=True), never switch one on.
(n, key or None, module, lane, extends)"""
IDEAS = [
    (1, "bestMoment", "glow", "vibeloop3", ""), (2, "mapMemories", "glow", "vibeloop3", ""), (3, None, "glow", "vibeloop3", "hushToGlow #368"),
    (4, "adTips", "ads", "vibeloop4", ""), (5, "shopNearMe", "glow", "vibeloop3", ""), (6, None, "party", "vibeloop7", "clear_sound.py"),
    (7, None, "core", "vibeloop3", "low_battery.py"), (8, "timeCapsule", "glow", "vibeloop3", ""), (9, "moodFeed", "glow", "vibeloop3", ""),
    (10, "voicePost", "glow", "vibeloop3", ""), (11, "helpReply", "rji", "vibeloop10", ""), (12, "tripStory", "glow", "vibeloop3", ""),
    (13, "familyCircle", "hush", "vibeloop6", ""), (14, "boostPost", "ads", "vibeloop4", ""), (15, "shopCounter", "hush", "vibeloop8", ""),
    (16, "creatorSplit", "money", "vibeloop7", ""), (17, None, "glow", "vibeloop3", "regional_trends.py"), (18, None, "admin", "vibeloop1", "feature_registry.py"),
    (19, "healthBoard", "admin", "vibeloop1", ""), (20, "rjiDayPlan", "rji", "vibeloop10", ""), (21, "billReader", "rji", "vibeloop10", ""),
    (22, None, "party", "vibeloop10", "routes_micro.py quiz"), (23, "langBridge", "rji", "vibeloop10", ""), (24, "walkUnlock", "map", "vibeloop3", ""),
    (25, "safeRoute", "map", "vibeloop3", ""), (26, "mapStories", "map", "vibeloop3", ""), (27, None, "hush", "vibeloop3", "lostFound"),
    (28, "splitBill", "money", "vibeloop6", ""), (29, None, "hush", "vibeloop6", "live_location.py"), (30, "callBoard", "hush", "vibeloop6", ""),
    (31, "multiStop", "lift", "vibeloop8", ""), (32, "groupBuy", "money", "vibeloop8", ""), (33, None, "shop", "vibeloop8", "trust_score.py"),
    (34, None, "glow", "vibeloop7", "remix"), (35, None, "glow", "vibeloop7", "3D story maker"), (36, "creatorMap", "glow", "vibeloop7", ""),
    (37, "footfallAds", "ads", "vibeloop4", ""), (38, "weatherAds", "ads", "vibeloop4", ""), (39, "budgetGuard", "ads", "vibeloop4", ""),
    (40, "featurePlayground", "admin", "vibeloop1", ""), (41, "abuseRadar", "admin", "vibeloop1", ""), (42, None, "glow", "vibeloop3", "regional_trends.py worldWindow"),
    (43, "festivalCalendar", "glow", "vibeloop6", ""), (44, "festivalBooster", "ads", "vibeloop4", ""), (45, "motherTongue", "core", "vibeloop6", ""),
    (46, "stateLeague", "glow", "vibeloop7", ""), (47, "villageListing", "map", "vibeloop6", ""), (48, None, "shop", "vibeloop8", "trust_score.py"),
    (49, "matchRooms", "party", "vibeloop6", ""), (50, "examMode", "glow", "vibeloop6", ""), (51, "monsoonAlerts", "map", "vibeloop3", ""),
    (52, None, "map", "vibeloop3", "glow_trails.py"), (53, "regionalAdPacks", "ads", "vibeloop4", ""), (54, "electionSafe", "ads", "vibeloop4", ""),
    (55, None, "hush", "vibeloop6", "campus_buzz.py"), (56, "farmerMap", "map", "vibeloop6", ""), (57, "statePages", "landing", "vibeloop9", ""),
    (58, "districtInvites", "glow", "vibeloop6", ""), (59, "kiranaCatalogue", "shop", "vibeloop8", ""), (60, "partyKaraoke", "party", "vibeloop7", ""),
]
# vl6 preview ideas (owner yes 21 Dec via vibeloop1, page DKUGhKpFVNdGVSPUrGXU3t): only the ones no module covers yet get a key.
IDEAS_VL6 = [("b11", "callAgenda", "hush", "vibeloop6", ""), ("b23", "partyBreak", "party", "vibeloop6", ""), ("b24", "partyHighlights", "party", "vibeloop6", "")]
NEW_KEYS = [k for _, k, *_ in IDEAS + IDEAS_VL6 if k]
MONEY = {"splitBill", "groupBuy", "creatorSplit"}   # also need the payments switch; nothing moves money until the owner says so
