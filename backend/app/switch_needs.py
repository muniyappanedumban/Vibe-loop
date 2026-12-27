"""Needs that a switch had but did not say (vibeloop3, 27 Dec). A part whose own page asks a second switch stayed shut although
the admin had switched it on. Read last, after every part has written its own line: it only adds to feature_registry.META, so the
admin page shows and offers what is missing. It opens nothing. Only where every page of a switch is closed without the other one: where a part of it works alone, its line on the admin page says "also needs". tests/test_switch_needs.py asks each door."""
from .feature_registry import META

ALSO: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("adPreCheck", "adsEarnings", "bizWeek", "siteCheck", "leadLeague", "leadWaiting"), ("adsManager",)),
    **dict.fromkeys(("leadBoard", "leadConsent", "leadCostAlert", "leadQuote"), ("leadForms",)),
    **dict.fromkeys(("rajiCrew", "rajiLoopResearch", "rajiReplyDrafts", "rajiSkills", "rjiTools"), ("rjiChat",)),
    **dict.fromkeys(("sitesResume", "sitesBusiness", "sitesBio", "sitesCards", "sitesIdCards", "sitesDownloads", "sitesPrint", "sitesRaji", "sitesVersions",
                     "sitesDomains", "sitesSeo", "sitesAnalytics", "sitesForms"), ("sites",)),
    "abuseRadar": ("zoneHeat",), "entRji": ("rji",), "farmerMap": ("businessList",), "linkStats": ("shortLinks",),
    "matchRooms": ("matchVibes",), "partnerReviews": ("priceCompare",), "shopLiveMap": ("shopDrivers",),
    # doors that only save
    **dict.fromkeys(("adCreditGift", "adHealth", "footfallAds"), ("adsManager",)),
    **dict.fromkeys(("festivalMaker", "makerRaji", "rajiPriceWatch", "rajiScript", "rajiSiteWords"), ("rji", "rjiChat")),
    **dict.fromkeys(("rajiGifts", "rajiReelCart"), ("shop",)),
    "autoEdits": ("videoTimeline",), "billReader": ("rji", "rjiVision"), "bizKhataNudge": ("shopKhata",), "creatorRooms": ("creatorTeams",),
    "driverCash": ("shop", "shopDrivers"), "groupStage": ("groupCallRooms",), "maskedContact": ("leadForms",), "placeClaimSms": ("businessList",),
    "sfCustomTemplates": ("smartFilters",), "shopHoods": ("townBoard",), "siteReport": ("publicSite.discover",), "splitBill": ("chatUpi",),
    "townIdentity": ("hoodFind",),
}

for _k, _more in ALSO.items():
    _g, _who, _risk, _deps = META[_k]
    META[_k] = (_g, _who, _risk, [*_deps, *(d for d in _more if d not in _deps)])
