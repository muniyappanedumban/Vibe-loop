"""Needs that a switch had but did not say (vibeloop3, 27 Dec). A part whose own page asks a second switch stayed shut although
the admin had switched it on. Read last, after every part has written its own line: it only adds to feature_registry.META, so the
admin page shows and offers what is missing. It opens nothing. tests/test_switch_needs.py asks each door."""
from .feature_registry import META

ALSO: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("adDailyHush", "adEffects", "adPreCheck", "adsEarnings", "adworks.studioCreatives", "bizWeek", "siteCheck", "leadLeague", "leadWaiting"), ("adsManager",)),
    **dict.fromkeys(("leadBoard", "leadCallback", "leadConsent", "leadCostAlert", "leadQuote"), ("leadForms",)),
    **dict.fromkeys(("rajiCrew", "rajiLoopResearch", "rajiReplyDrafts", "rajiSkills", "rjiTools"), ("rjiChat",)),
    **dict.fromkeys(("sitesResume", "sitesBusiness", "sitesBio", "sitesCards", "sitesIdCards", "sitesDownloads", "sitesPrint", "sitesRaji", "sitesVersions",
                     "sitesDomains", "sitesSeo", "sitesAnalytics", "sitesForms"), ("sites",)),
    **dict.fromkeys(("viewIncome", "adShare"), ("incomePage",)),
    "abuseRadar": ("zoneHeat",), "billHush": ("transactions",), "entRji": ("rji",), "farmerMap": ("businessList",), "linkStats": ("shortLinks",),
    "matchRooms": ("matchVibes",), "partnerReviews": ("priceCompare",), "rjiWhen": ("rjiAutomation",), "shopLiveMap": ("shopDrivers",),
    "walkUnlock": ("shop", "shopOffers"), "cashDelivery": ("shop",), "cashHelper": ("shop", "shopHome"),
}

for _k, _more in ALSO.items():
    _g, _who, _risk, _deps = META[_k]
    META[_k] = (_g, _who, _risk, [*_deps, *(d for d in _more if d not in _deps)])
