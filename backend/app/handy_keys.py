"""Handy answers: the switches (owner's yes, 26 Dec 2026; vibeloop4). Pure data, no imports, so config_resolver and feature_registry can both read it.
One main switch and one for each part of the app, all OFF, with the usual control of the Feature Center (per person, state, plan, share, holds, history, rollback).
Each of the 240 answers has its own on/off and its own rules on top: handy.py and the page "Handy answers" of the admin panel."""
MAIN = "handy"
# part, module, kind, name, where
PARTS = [
    ("feed", "glow", "normal", "Glow feed", "Glow home, Find and comments"),
    ("video", "glow", "normal", "Stories and videos", "Stories, Videos and series"),
    ("make", "glow", "normal", "Create", "the camera and the photo, video and design makers"),
    ("chat", "hush", "safety", "Hush chat", "one-to-one chats. Everything is worked out on the phone; no message is read by us"),
    ("call", "hush", "normal", "Calls", "voice, video and group calls"),
    ("group", "hush", "normal", "Groups and communities", "Hush groups, local groups and events. Worked out on the phone"),
    ("raji", "both", "normal", "RAJI", "RAJI in chat, by voice and inside every page"),
    ("day", "both", "normal", "My Day", "My Day. What a person writes stays on the phone"),
    ("family", "hush", "normal", "Family and elders", "My family, Elder Mode and family groups"),
    ("shop", "glow", "normal", "Shop and stores", "the Shop, VIBE STORE and store pages"),
    ("move", "glow", "normal", "Delivery and Lift", "drivers, parcels and Lift"),
    ("trip", "map", "normal", "Travel and VibeMap", "trips, VibeMap and the local guide"),
    ("work", "glow", "normal", "Jobs, learning, colleges", "Jobs, Learn and colleges"),
    ("play", "both", "normal", "Games and watching", "chat games, competitions and Party"),
    ("creator", "glow", "normal", "Creators", "Creator Studio, earnings and brand work"),
    ("biz", "glow", "normal", "Business and leads", "business pages, leads and bookings"),
    ("ads", "glow", "high", "Ads Manager", "Ads Manager in the app and on the website. Ads stay on Glow only"),
    ("pay", "both", "normal", "Payments and money", "payments, plans, bills and My money. They only calculate; no money moves"),
    ("safe", "both", "safety", "Safety and privacy", "the Safety centre, sign-in and reports"),
    ("set", "both", "normal", "Notices, settings, languages", "notifications, the Control Room and languages"),
    ("web", "links", "normal", "Web app and websites", "the web app, the public website and LoopVib Sites"),
    ("admin", "both", "normal", "Admin and staff", "the admin panel. Only staff see these"),
    ("fast", "both", "normal", "Speed, offline, quality", "how quick and smooth every page is"),
    ("home", "both", "normal", "Home, services, pets", "Home services, the home part of My Day and Pet Corner"),
]
KEY = {p[0]: "handy" + p[0].capitalize() for p in PARTS}
NEW_KEYS = [MAIN, *KEY.values()]
META_ROWS = {MAIN: ("both", "vibeloop4", "normal", []), **{KEY[p[0]]: (p[1], "vibeloop4", p[2], [MAIN]) for p in PARTS}}
LINES = {MAIN: {"name": "Handy answers", "line": "240 small answers for every part of LoopVib. The main switch: while it is off, nobody sees any of them."},
         **{KEY[p[0]]: {"name": f"Handy answers: {p[3]}", "line": f"The ten answers for {p[4]}. Each one also has its own on and off on the page Handy answers."} for p in PARTS}}
# The one number an admin can change in an answer: what it means, the usual value, least, most.
NUM: dict[str, tuple[str, int, int, int]] = {
    "feed-fair-share-cap": ("Most of one page that one account may take, %", 25, 5, 60),
    "feed-night-hold": ("Most minutes a post waits", 30, 5, 120),
    "video-swipe-speed-care": ("Minutes between two questions", 20, 5, 240),
    "chat-long-silence-opener": ("Days without a message", 60, 14, 365),
    "chat-one-buzz": ("Messages of one chat within this many seconds ring once", 10, 2, 60),
    "call-both-on-mute": ("Minutes of silence before it asks", 3, 1, 30),
    "group-newcomer-welcome": ("Minutes without an answer before a member is asked", 20, 5, 240),
    "group-rumour-brake": ("Chats a passed-on message may reach in an hour", 40, 5, 200),
    "raji-trust-steps": ("Yes in a row before RAJI offers it", 5, 3, 20),
    "day-rest-your-eyes": ("Minutes of screen before a break", 20, 10, 120),
    "ads-small-shop-seat": ("Every ... ad place is kept for a small shop", 5, 2, 20),
    "ads-already-bought-it": ("Days without the ad after somebody bought the thing", 25, 1, 365),
    "ads-paid-by-attention": ("Seconds on the screen before an ad counts", 1, 1, 10),
    "safe-slow-down-hold": ("Minutes a hurried payment waits", 30, 5, 240),
    "safe-too-much-attention": ("Reactions to old posts in ten minutes", 11, 8, 100),
    "set-buzz-budget": ("Buzzes a day", 5, 1, 20),
}
OWN_NUM = ("set-buzz-budget",)      # people choose this one for themselves; the admin's number is where it starts
PLACE = ("ads-slip-of-the-finger", "ads-small-shop-seat", "ads-already-bought-it", "ads-paid-by-attention")      # rules of the ad place: what a business pays can't depend on who looks, so they are on for everybody or for nobody
SAME = ("feed-fair-share-cap", *PLACE)      # nobody hides these for themselves
# These help inside a part that has its own switch. While that one is off for everybody there is nothing to help with, and the admin reads it next to the answer.
ALSO: dict[str, tuple[str, ...]] = {"raji-how-sure-am-i": ("rji", "rajiSources"), **{f"raji-{i}": ("rji",) for i in ("one-at-a-time", "works-it-out-twice", "memory-that-fades", "trust-steps", "can-i-undo-it", "now-or-later", "handover-note", "you-said-before")},
    **{i: ("shop",) for i in ("shop-forgot-something", "shop-runs-small", "shop-can-i-carry-it", "move-address-doctor")}, "safe-slow-down-hold": ("chatUpi",), "play-kind-rematch": ("chatGames",), "fast-data-diet": ("hlsRenditions",), "fast-send-only-the-change": ("drafts",)}
# These wait for something the app does not have yet. The admin sees the reason, and nobody can switch them on by mistake.
WAITS: dict[str, str] = {"fast-warm-phone-care": "The phone tells its temperature only to a new build of the app. It can be tried here, and it works by itself after the next app build."}
