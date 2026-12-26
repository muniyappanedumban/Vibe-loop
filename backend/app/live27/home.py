"""Live engines: festivals, birthdays, the pet and the family. The same shapes as in engines27.py; drawn by assets/live/g_home.js, the small server parts are in live_home.py.
Sky, colour and kites open only on a festival day that staff confirmed and that is no quiet day (festival_looks.current)."""
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    ("lanternSky", "lantern", "glow", "normal", ["festivalLooks"], "Lantern sky", "On a festival of lamps people let one light go with a short wish. Everybody sees how many there are today, never whose they are."),
    ("colourStorm", "storm9", "glow", "normal", ["festivalLooks"], "Colour storm", "On a festival of colours people throw colour at their own photo, or at the profile picture of a friend who allows it."),
    ("kiteDuel", "kite", "hush", "normal", ["festivalLooks", "realtime"], "Kite duel", "On a kite festival two people of a chat cross their strings, live. No score is kept and nothing can be won."),
    ("candleBlow", "candles", "both", "normal", [], "Blow the candles", "A birthday cake in the dark. Blow at the phone, or hold a finger. The sound only becomes a number on the phone, nothing is recorded."),
    ("petStar", "petstar", "glow", "normal", [], "Pet star", "A person's own pet as the star of four small films, from its page in Pet Corner or from a photo they choose."),
    ("storyLamp", "lamp9", "hush", "normal", ["voiceNotes"], "Story lamp", "While a voice note plays, a lamp throws one of two shadow stories on the wall. It opens at the note, inside its chat only."),
    ("familyFrame", "frame9", "both", "normal", [], "Family frame", "An old photo in a gold frame gets its colour back under a finger. A person may hang one for their family and take it down any time."),
]
_P = {"min": 30, "max": 200}
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("lanternSky", "lanternDrift", "sp", "Lantern sky: how fast the lights rise (%)", "int", 100, "People can change it.", _P, 100),
    ("colourStorm", "stormCloud", "sz", "Colour storm: size of the clouds (%)", "int", 100, "People can change it.", {"min": 60, "max": 150}, 100),
    ("kiteDuel", "kiteColour", "c", "Kite duel: colour of the kite", "enum", "Red", "People can choose another.", {"options": ["Red", "Green", "Violet"]}, 0),
    ("candleBlow", "candleBreath", "s", "Blow the candles: how much breath it takes (%)", "int", 100, "Less is easier.", {"min": 40, "max": 200}, 100),
    ("petStar", "petKind", "kd", "Pet star: what the pet is", "enum", "Dog", "People choose their own.", {"options": ["Dog", "Cat", "Bird", "Rabbit", "Other pet"]}, 0),
    ("petStar", "petFilm", "fl", "Pet star: first film", "enum", "The Last Biscuit", "A swipe brings the next one.", {"options": ["The Last Biscuit", "Star of the North", "Sofa, Interrupted", "Night Watch"]}, 0),
    ("storyLamp", "lampStory", "st", "Story lamp: story of the shadows", "enum", "The tiger and the boat", "People can choose the other one.", {"options": ["The tiger and the boat", "The moon thief"]}, 0),
    ("familyFrame", "frameFades", "f", "Family frame: turns brown again by itself", "bool", True, "Off = the colour stays.", {}, 0),
]
IN_PLACE = ("kiteDuel", "storyLamp")      # inside a chat, under its lock; no way in for RAJI
WORDS = {"lanternSky": ("lantern sky", "let a light go"), "colourStorm": ("colour storm", "color storm"), "candleBlow": ("blow the candles", "birthday candles"), "petStar": ("pet star", "pet film"), "familyFrame": ("family frame", "old family photo")}
# Which drawings of the festival catalogue belong to a sky of lamps, to colour and to kites (mobile/src/lib/live27/homeReal.ts has the last two too).
LAMPS = ("page:diya", "page:lamprows", "page:riverlamps", "page:ghatlamps", "page:waterlamps", "page:earthlamps", "page:forestlamps", "page:fortlamps", "page:palmlamps", "page:butterlamps", "page:lantern", "page:starpaper", "page:palacelights", "page:duneslights", "riverlamps", "lamps", "lanterns", "candles")
COLOURS = ("page:powder", "powder", "page:bluedust", "page:moondance")
KITES = ("page:kites", "kites", "page:tilsun", "page:nightkites")
