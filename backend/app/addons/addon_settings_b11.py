"""Admin switches for add-on batch 11 (merged into user_app.SETTINGS) — Glow: social play."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.glow.playlistPins", "glow", "Add-on: Playlist Pins (share song links with a mood tag; others save them; weekly top pins)", "bool", True, True),
    _s("addons.glow.playlistPinsPerDay", "glow", "Playlist Pins: songs each person can pin per day", "int", 10, True, min=1, max=100),
    _s("addons.glow.twoTruths", "glow", "Add-on: Two-Truths Game (three statements, followers guess the lie)", "bool", True, True),
    _s("addons.glow.twoTruthsRevealAt", "glow", "Two-Truths Game: guesses that auto-reveal the lie", "int", 10, True, min=1, max=1000),
    _s("addons.glow.bucketBoard", "glow", "Add-on: Bucket Board (public bucket list, done with a photo, friends say 'me too')", "bool", True, True),
    _s("addons.glow.bucketMaxItems", "glow", "Bucket Board: most items on one board", "int", 100, True, min=5, max=1000),
    _s("addons.glow.throwbackThursday", "glow", "Add-on: Throwback Thursday (weekly staff prompt; repost one of your old posts with a caption)", "bool", True, True),
    _s("addons.glow.throwbackMinAgeDays", "glow", "Throwback Thursday: how old a post must be to count (days)", "int", 30, True, min=1, max=3650),
    _s("addons.glow.vibeSwap", "glow", "Add-on: Vibe Swap (monthly random pairs swap one recommendation each)", "bool", True, True),
    _s("addons.glow.shoutoutSwap", "glow", "Add-on: Shoutout Swap (mutual shoutouts between creators of a similar size)", "bool", True, True),
    _s("addons.glow.shoutoutRangePct", "glow", "Shoutout Swap: follower-count range around yours (± percent, never under ±10 followers)", "int", 50, True, min=5, max=500),
    _s("addons.glow.shoutoutRequestsPerDay", "glow", "Shoutout Swap: requests each person can send per day", "int", 5, True, min=1, max=50),
]
