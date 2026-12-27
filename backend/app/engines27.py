"""The live engines (owner 26 Dec 2026: the page "LoopVib 2027 engines", 107 of them), tab LoopVib15. Pure data, no app imports, so config_resolver, feature_registry,
user_app and rji_chat can all read it. A switch stands here only when its engine is built; every switch is OFF. Admin control is what exists already: the Feature
Center (on/off, one person, place, age, plan, % of people, holds, undo) and App settings for each engine's own values. A person may switch each one off for themselves.
Part 1 is drawn on the person's phone from their own photo or words (live_page.py): nothing is uploaded and nothing is paid.
(key, id on the page, module, kind, needs, name, line)."""
ENGINES = [
    ("rackFocus", "rack", "glow", "normal", ["photoLight"], "Move the focus", "Tap the person or what is behind them, and the sharp part of the photo moves there, like a film camera."),
    ("stepInside", "inside", "glow", "normal", ["photoLight"], "Step inside a photo", "Drag to look around inside one flat photo. The person stands in front and the place moves behind."),
    ("lightMixer", "mixer", "glow", "normal", ["photoLight"], "Light mixer", "Four lights on one photo, each pushed up or down after it was taken. The same photo can be night, dawn or party."),
    ("cinemagraph", "cine", "glow", "normal", ["movingPhotos"], "One moving part", "People paint over the part of a photo that should move. The rest stays still."),
    ("studioLight", "studio", "glow", "normal", ["photoLight"], "Studio light", "A lamp to hold and move around the face, in any colour, with a light from the back."),
    ("hologram", "holo", "glow", "normal", ["movingPhotos"], "Hologram", "The person in a photo stands in a beam of light. Drag to look around them."),
    ("portalWindow", "portal", "glow", "normal", ["studioProjects"], "Window in a photo", "A round window in a photo that looks into another place. It can be moved and made bigger."),
    ("materialMe", "mater", "glow", "normal", ["photoMaker"], "Gold, glass or marble me", "Turns the person in a photo into chrome, gold, glass, marble, neon or pearl."),
    ("timeSlice", "slice", "glow", "normal", ["movingPhotos"], "A day in strips", "One photo cut into strips, each in the light of another hour from sunrise to midnight."),
    ("titleBehind", "behind", "glow", "normal", ["studioProjects"], "Title behind you", "A word that stands behind the person in a photo, like a film title."),
    ("multiMe", "multi", "glow", "normal", ["studioProjects"], "Many of me", "Tap a spot and the person of the photo stands there too, up to the number you set."),
    ("longExposure", "expo", "glow", "normal", ["photoLight"], "Draw with light", "The photo is dark and a finger is the torch. What the light touches can be seen."),
    ("innerWorld", "inner", "glow", "normal", ["photoMaker"], "A place inside a person", "A lake, a street or a room seen inside the shape of the person."),
    ("colourWheels", "wheels", "glow", "normal", ["darkroom"], "Colour wheels", "Three wheels for the shadows, the middle and the lights of a photo, as film people use them."),
    ("filmPoster", "poster", "glow", "normal", ["posterMaker"], "Film poster", "Turns a photo into a film poster, with six layouts and the person's own title."),
    ("dollyZoom", "dolly", "glow", "normal", ["movingPhotos"], "World rushes in", "The person stays the same size while the place behind them comes closer or goes away."),
    ("struckMedal", "medal", "glow", "normal", ["creatorMilestones"], "Struck medal", "Type the words, hit it once, and a metal medal is struck for somebody. It is a picture and has no money value."),
    ("holoPass", "pass", "glow", "normal", ["subscriptions"], "Shiny card", "A card with the person inside it and foil that shines where the finger is. It is a picture, not a ticket."),
    ("chromeName", "chrome", "glow", "normal", ["profileThemes"], "Name in metal", "A name in liquid metal, with a light that people move around it."),
    ("signGlass", "sign", "glow", "normal", ["creatorMilestones"], "Sign the photo", "A person signs their own photo with ink that follows the speed of the hand."),
    # part 2: several own photos, an own wall, one line of words
    ("photoTrailer", "trailer", "glow", "normal", ["lifeReel"], "Trailer from photos", "Four to twelve photos become a short film trailer, cut on the beat, with the person's own lines and title."),
    ("photoTable", "photos", "glow", "normal", ["chatMedia"], "Photos on a table", "People's own photos lie on a table. They push them, pile them up, and tap one to pick it up."),
    ("photoCuts", "cut", "glow", "normal", ["studioJobs"], "Film cuts by hand", "A finger slides from one photo to the next in one of eight film cuts, such as whip, ink or melt."),
    ("wallPaint", "paint", "glow", "normal", ["shopHomeHelp"], "Try a wall colour", "Roll a new colour on a photo of your own wall. The light of the room stays on it. It is a picture, not a promise of the shade."),
    ("sceneWords", "write", "glow", "normal", ["storyMaker"], "A scene from one line", "One line of words sets the place, the hour and the weather of a drawn scene. The person's own photo can stand in it."),
    # part 3: something real of the person; without it nothing is drawn
    ("weekAura", "aura", "glow", "normal", ["weekRecap", "vibePulse"], "Your week as a glow", "A person's last seven days as a glow: loud days burn, calm days breathe. Counted from their own messages and posts, for their eyes."),
    ("livingTicket", "ticket", "glow", "normal", ["travel", "travelTickets", "travelGo"], "Shiny travel keepsake", "A ticket saved in My tickets becomes a shiny card to tilt and tear. It says it is a keepsake, and the booking code is not on it."),
    ("voiceSculpture", "sculpt", "hush", "normal", ["voiceLooks", "voiceNotes"], "Voice note as a shape", "A voice note in a chat becomes a glowing shape that turns while it plays. For looking only."),
    ("photoTunnel", "tunnel", "hush", "normal", ["chatMedia"], "Fly through a chat's photos", "The newest photos of a chat, flown through month by month, inside the chat's own media page. For looking only."),
]
# (engine, setting, control on the page, label, type, default, help, limits, steps in one). The path is defaults.social.<setting>; a whole number of the admin divided by the last field is what the page gets.
OPTIONS = [
    ("rackFocus", "rackBlur", "b", "Move the focus: how soft the rest is (%)", "int", 100, "People can change it.", {"min": 30, "max": 160}, 100),
    ("stepInside", "insideDepth", "d", "Step inside a photo: depth (%)", "int", 100, "People can change it.", {"min": 30, "max": 160}, 100),
    ("lightMixer", "mixerWarm", "w", "Light mixer: warmth", "int", 0, "Below 0 = colder. People can change it.", {"min": -100, "max": 100}, 100),
    ("cinemagraph", "cineSpeed", "sp", "One moving part: speed (%)", "int", 38, "People can change it.", {"min": 10, "max": 100}, 100),
    ("studioLight", "studioRim", "rim", "Studio light: light from the back (%)", "int", 80, "People can change it.", {"min": 0, "max": 150}, 100),
    ("hologram", "holoBeam", "c", "Hologram: colour of the beam", "enum", "Ice", "People can choose another.", {"options": ["Ice", "Violet", "Mint", "Amber"]}, 0),
    ("portalWindow", "portalTo", "to", "Window in a photo: the other side", "enum", "Lake", "People can choose another.", {"options": ["Lake", "Loft", "Street"]}, 0),
    ("portalWindow", "portalSize", "r", "Window in a photo: size", "int", 92, "People can change it.", {"min": 50, "max": 130}, 1),
    ("materialMe", "materSpin", "sp", "Gold, glass or marble me: how fast the light turns (%)", "int", 50, "0 = it stands still.", {"min": 0, "max": 150}, 100),
    ("timeSlice", "sliceCount", "n", "A day in strips: strips", "int", 8, "People can change it.", {"min": 3, "max": 14}, 1),
    ("titleBehind", "behindStyle", "st", "Title behind you: letters", "enum", "Solid", "People can choose another.", {"options": ["Solid", "Outline", "Sunset"]}, 0),
    ("multiMe", "multiMost", "mx", "Many of me: most copies", "int", 6, "Two to seven.", {"min": 2, "max": 7}, 1),
    ("longExposure", "expoSecs", "t", "Draw with light: how long (seconds)", "int", 9, "People can change it.", {"min": 4, "max": 20}, 1),
    ("longExposure", "expoLight", "c", "Draw with light: colour", "enum", "Warm", "People can choose another.", {"options": ["Warm", "Ice", "Rainbow"]}, 0),
    ("innerWorld", "innerPlace", "w", "A place inside a person: which place", "enum", "Lake", "People can choose another.", {"options": ["Lake", "Street", "Loft"]}, 0),
    ("colourWheels", "wheelsContrast", "ct", "Colour wheels: contrast (%)", "int", 108, "People can change it.", {"min": 70, "max": 150}, 100),
    ("colourWheels", "wheelsColour", "st", "Colour wheels: colour (%)", "int", 108, "0 = black and white.", {"min": 0, "max": 180}, 100),
    ("struckMedal", "medalMetal", "m", "Struck medal: metal", "enum", "Gold", "People can choose another.", {"options": ["Gold", "Silver", "Copper"]}, 0),
    ("chromeName", "chromeFinish", "m", "Name in metal: finish", "enum", "Chrome", "People can choose another.", {"options": ["Chrome", "Gold", "Pearl", "Night blue"]}, 0),
    ("signGlass", "signInk", "i", "Sign the photo: ink", "enum", "Gold", "People can choose another.", {"options": ["Gold", "Neon", "White"]}, 0),
    ("signGlass", "signReplay", "rp", "Sign the photo: writes itself again", "bool", True, "People can switch it off.", {}, 0),
    ("photoTrailer", "trailerBeat", "b", "Trailer from photos: beats a minute", "int", 118, "Faster beats make a shorter trailer.", {"min": 90, "max": 150}, 1),
    ("photoTable", "tableSlide", "fr", "Photos on a table: how far they slide (%)", "int", 150, "People can change it.", {"min": 50, "max": 300}, 100),
    ("photoCuts", "cutsSpeed", "sp", "Film cuts by hand: speed (%)", "int", 100, "People can change it.", {"min": 40, "max": 200}, 100),
    ("photoCuts", "cutsChange", "au", "Film cuts by hand: another cut each time", "bool", True, "People can switch it off.", {}, 0),
    ("wallPaint", "wallRoller", "r", "Try a wall colour: size of the roller", "int", 30, "People can change it.", {"min": 14, "max": 46}, 1),
    ("wallPaint", "wallLight", "l", "Try a wall colour: light in the room", "enum", "Day", "People can choose another.", {"options": ["Day", "Evening", "TV on"]}, 0),
    ("livingTicket", "ticketLook", "look", "Shiny travel keepsake: picture", "enum", "Dawn", "People can choose another.", {"options": ["Dawn", "Sunset", "City"]}, 0),
    ("voiceSculpture", "sculptTurn", "sp", "Voice note as a shape: how fast it turns (%)", "int", 60, "0 = only by hand.", {"min": 0, "max": 200}, 100),
    ("photoTunnel", "tunnelDrift", "sp", "Fly through a chat's photos: drift (%)", "int", 35, "0 = only by hand.", {"min": 0, "max": 100}, 100),
    ("filmPoster", "posterFirst", "ly", "Film poster: first layout", "int", 1, "One to six. A tap brings the next one.", {"min": 1, "max": 6}, 1),
    ("dollyZoom", "dollyPull", "pl", "World rushes in: how strong (%)", "int", 190, "People can change it.", {"min": 80, "max": 260}, 100),
    ("sceneWords", "scenePerson", "fr", "A scene from one line: size of the person (%)", "int", 100, "People can change it.", {"min": 70, "max": 130}, 100),
    ("sceneWords", "sceneRain", "wr", "A scene from one line: rain and mist (%)", "int", 100, "Only when the line speaks of them.", {"min": 30, "max": 140}, 100),
    ("holoPass", "cardShine", "fo", "Shiny card: shine (%)", "int", 100, "0 = a plain card.", {"min": 0, "max": 160}, 100),
    ("weekAura", "auraSparks", "sk", "Your week as a glow: sparks on the loudest day", "int", 26, "0 = none.", {"min": 0, "max": 60}, 1),
    ("stepInside", "stepInsideHourDay", "hr", "Step inside a photo: hour of the day (×10)", "int", 183, "People can change it.", {"min": 0, "max": 239}, 10),      # 27 Dec (vibeloop2, audit of the engine cards): a page control that had no admin default
    ("photoTable", "photoTablePhotos", "n", "Photos on a table: photos", "int", 9, "People can change it.", {"min": 5, "max": 12}, 1),      # 27 Dec (vibeloop2, audit of the engine cards): a page control that had no admin default
]
IN_PLACE = ("voiceSculpture", "photoTunnel")      # they open inside a chat, under its lock, so they have no page of their own and RAJI has no way in
try: from .live27 import PARTS, crowd as _c, shop as _s, road as _r, craft as _k, fest as _f, home as _h, city as _y, move as _m
except ImportError: from live27 import PARTS, crowd as _c, shop as _s, road as _r, craft as _k, fest as _f, home as _h, city as _y, move as _m      # read alone, by a script
_PARTS = dict(zip(PARTS, (_c, _s, _r, _k, _f, _h, _y, _m))); FILE = {e[0]: f"g_{n}.js" for n, p in _PARTS.items() for e in p.ENGINES}      # which file draws it; the first 29 are in the common ones
for _p in _PARTS.values(): ENGINES += _p.ENGINES; OPTIONS += _p.OPTIONS; IN_PLACE += tuple(_p.IN_PLACE)
CLIP = ("liveClipSecs", "Live photos: length of a saved clip (seconds)", 5, 2, 10)      # one value for all of them
NEW_KEYS = [e[0] for e in ENGINES]
BY_KEY = {e[0]: {"id": e[1], "name": e[5]} for e in ENGINES}
MODULE = {e[0]: e[2] for e in ENGINES}
META_ROWS = {e[0]: (e[2], "LoopVib15", e[3], e[4]) for e in ENGINES}
LINES = {e[0]: {"name": e[5], "line": e[6]} for e in ENGINES}
SETTINGS = [("defaults.social." + s, MODULE[k], label, kind, default, f"features.{k}: {help}", more) for k, s, _c, label, kind, default, help, more, _d in OPTIONS] \
    + [("defaults.social." + CLIP[0], "glow", CLIP[1], "int", CLIP[2], "Where the phone can write one.", {"min": CLIP[3], "max": CLIP[4]})] + _h.SETTINGS
# What a person may say to RAJI ("open the light mixer"): the chat opens the page only while its switch is on.
WORDS = {"rackFocus": ("move the focus", "rack focus"), "stepInside": ("step inside", "step inside a photo"), "lightMixer": ("light mixer",), "cinemagraph": ("cinemagraph", "moving part"),
         "studioLight": ("studio light", "face light"), "hologram": ("hologram",), "portalWindow": ("portal", "photo window"), "materialMe": ("gold me", "material me", "chrome me"), "timeSlice": ("time slice", "day in strips"),
         "titleBehind": ("title behind", "title behind me"), "multiMe": ("multi me", "many of me"), "longExposure": ("long exposure", "draw with light"), "innerWorld": ("inner world",), "colourWheels": ("colour wheels", "color wheels"),
         "filmPoster": ("film poster", "movie poster"), "dollyZoom": ("dolly zoom",), "struckMedal": ("medal", "medal maker"), "holoPass": ("shiny card", "holo pass"), "chromeName": ("chrome name", "name in metal"), "signGlass": ("sign my photo", "sign a photo", "sign photo"),
         "photoTrailer": ("trailer", "trailer maker", "photo trailer"), "photoTable": ("photo table", "photos on a table"), "photoCuts": ("film cuts", "photo cuts"), "wallPaint": ("wall colour", "wall color", "paint my wall"), "sceneWords": ("type a scene", "scene maker"),
         "weekAura": ("aura", "week glow"), "livingTicket": ("shiny ticket", "travel keepsake")}
for _p in _PARTS.values(): WORDS |= _p.WORDS
NAV = {w: ("Engines", BY_KEY[k]["name"], k, {"kind": k}) for k, ws in WORDS.items() for w in ws}
