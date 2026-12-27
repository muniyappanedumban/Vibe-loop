"""Live engines: calls, street and the way home. The same shapes as in engines27.py; drawn by assets/live/g_city.js."""
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    ("callWindow", "window1", "hush", "normal", ["calls"], "One window in a call", "Both people of a call wipe and write on the same cold glass. The lines live only inside the call and are not stored."),
    ("callStage", "callset", "hush", "normal", ["calls"], "Call as a film", "A running call looks like a film on your own phone: a tap is the next camera. Nothing is sent or recorded."),
    ("streetStage", "streetst", "glow", "normal", ["live"], "Street stage", "A live show whose host said it is for their neighbourhood group stands on a stage. A tap sends a real reaction. No place is shown."),
    ("walkHome", "walk", "hush", "safety", ["liveLocation", "onMyWay"], "Walk me home", "Chosen friends stay with a person on the way. Whoever lets go of the button is asked first, then the friends are told."),
    ("fanRiver", "river9", "glow", "normal", ["subscriptions"], "Fan river", "A person's real followers as lights in a river. A name is shown only for a follower who said yes to it."),
    ("skillReel", "skill", "glow", "normal", ["ownFoodVideo"], "Skill film", "Photos of your own work become a short opening like in a film, with your name and your craft. Nothing leaves the phone."),
    ("roomKey", "roomkey", "glow", "normal", ["travelRequests", "travelStays"], "Room key", "A stay the owner said yes to, shown as a key of glass over the real photo. It opens no real door, and says so."),
]
_C = "People can change it."
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("callWindow", "windowFog", "f", "One window in a call: how fast the glass gets foggy again (%)", "int", 100, "0 = it stays clear.", {"min": 0, "max": 300}, 100),
    ("callStage", "stageFilm", "g", "Call as a film: film", "enum", "Night train", _C, {"options": ["Night train", "First light", "Old studio"]}, 0),
    ("callStage", "stageSecs", "s", "Call as a film: seconds until the next camera", "int", 6, _C, {"min": 3, "max": 20}, 1),
    ("streetStage", "streetFade", "f", "Street stage: how fast the light fades (%)", "int", 100, "The number of reactions stays the real one.", {"min": 20, "max": 200}, 100),
    ("walkHome", "walkFriends", "k", "Walk me home: at most so many friends", "int", 4, "People choose them anew for each walk.", {"min": 2, "max": 5}, 1),
    ("walkHome", "walkAskSecs", "a", "Walk me home: seconds to answer before friends are told", "int", 15, "Counted by our server, not by the phone.", {"min": 10, "max": 60}, 1),
    ("walkHome", "walkLostSecs", "l", "Walk me home: seconds of silence before friends are told", "int", 90, "No net, or an empty battery.", {"min": 60, "max": 300}, 1),
    ("walkHome", "walkRestSecs", "r", "Walk me home: seconds of rest after \"I am fine\"", "int", 120, "Then we ask again.", {"min": 30, "max": 600}, 1),
    ("fanRiver", "fanLights", "n", "Fan river: at most so many lights", "int", 420, "Never more lights than followers.", {"min": 150, "max": 600}, 1),
    ("skillReel", "reelSecs", "s", "Skill film: seconds for each shot", "int", 3, _C, {"min": 2, "max": 6}, 1),
    ("roomKey", "keyHour", "hr", "Room key: light of which hour, in tenths", "int", 186, "186 = the light of early evening. Only the light on the photo, never a time of arrival. People can change it.", {"min": 60, "max": 235}, 10),
]
IN_PLACE = ("callWindow", "callStage", "streetStage", "roomKey")      # inside a call, the live list and a stay that was agreed; no way in for RAJI
WORDS = {"walkHome": ("walk me home", "walk home with friends"), "fanRiver": ("fan river", "river of followers"), "skillReel": ("skill film", "film of my work")}
