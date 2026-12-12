"""R72 slice 3 (vibeloop7): screen parts built so their motion keys have something to move. Each part has its own switch,
OFF until the admin turns it on; the app reads features.<name> === true, so a missing or false switch shows the screen
exactly as before. All of them use data the API already returns (nothing new is stored on the server)."""
from .config_resolver import BASE
from .feature_registry import META

# switch -> what it depends on (another switch that must also be on)
PARTS: dict[str, list[str]] = {
    "exploreCaptions": [], "exploreCollabAvatars": [], "explorePeek": [], "exploreAltText": ["explorePeek"],
    "exploreReactions": ["explorePeek"], "exploreSaveToCollection": ["explorePeek"], "exploreTranslate": ["explorePeek", "translation"],
    "exploreOwnStats": ["explorePeek", "creatorAnalytics"], "exploreSuggestions": [],
    "flicksSeekTap": [], "flicksSpeedChip": [], "flicksBuffering": [], "flicksWatchAgain": [], "flicksSwipeHint": [], "flickFit": [], "flicksSoundPage": ["sounds"],
    "productWishlist": [], "productZoom": [], "audioWaveform": [],
    "searchRecentRemove": [], "noticeDayHeaders": [], "profileCoverParallax": [], "highlightsViewer": ["highlights"], "blinkArchiveMonths": [],
    "blogReadProgress": [], "earnDonut": [], "earnPayoutCountdown": [], "insightsReachBars": [], "growthStreak": [],
    "lensTapFocus": [], "lensGrid": [], "liveSignalBars": [], "liveNewFollowers": [], "flopLessonFlip": [],
    "editorTimelinePinch": [], "editorClipDrag": [],
    # round 2 (coordinator): server parts too
    "photoTags": [], "reposts": [], "duckCurve": ["videoTimeline"], "productVariants": ["store"],
}
for _k, _d in PARTS.items():
    BASE["features"].setdefault(_k, False)
    META[_k] = ("glow", "vibeloop7", "normal", _d)
