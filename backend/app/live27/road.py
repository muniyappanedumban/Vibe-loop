"""Live engines: the chat, the trip and the ride. The same shapes as in engines27.py; drawn by assets/live/g_road.js."""
_P = {"min": 50, "max": 180}
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    # the chat
    ("chatCinema", "cinema", "hush", "normal", [], "Chat as a film", "The newest messages of a chat play back as a film scene on the phone. Inside that chat only, and only for looking."),
    ("roundTable", "round", "hush", "normal", [], "Round table for calls", "People of a group voice call sit around a table, and the light follows whoever speaks. The call itself stays the same."),
    ("nightOut", "night", "hush", "normal", ["chatPlan"], "Free hours in a group plan", "In a group's plan people give their free hours. The app shows the time that suits all of them and what fits into it."),
    ("typedAlive", "alive", "hush", "normal", [], "Typed alive", "A line plays back the way it was typed: fast letters are light, slow ones are heavy. It becomes a picture or a clip."),
    ("bubbleStuff", "bubs", "hush", "normal", [], "Messages of glass and wood", "The last messages of a chat made of glass, steel, velvet, neon, pearl or wood. A tap changes one. Only for looking."),
    ("touchSync", "touch", "hush", "normal", ["realtime"], "Touch together", "Two people of a chat hold the same place on the glass at the same time until a light opens. Nothing of it is stored."),
    ("litWindows", "windows", "hush", "normal", ["realtime"], "Lit windows", "Friends who are online are lit windows of one house at night. It shows only what people let their friends see."),
    # the trip
    ("tripGlobe", "globe", "glow", "normal", ["travel", "travelTrips"], "My trips on a globe", "A person's own trips as lines of light on a turning planet. Only stops chosen from the list of places have a point."),
    ("dreamPlace", "dream", "glow", "normal", [], "A place by feeling", "Move sea, snow, hills and night life, and a drawn land follows. Real places come only from the list of places."),
    ("goldenSeat", "golden", "glow", "normal", ["travel", "travelMap", "travelStreets"], "The golden window seat", "Two places, a day and an hour: which window gets the low sun. Counted for a straight way; the real way may bend."),
    ("balconyView", "view", "glow", "normal", [], "A balcony at any hour", "A drawn room with a drawn view of sea, hills or city, at any hour and floor. It says it is not a real room."),
    ("dronePreview", "drone", "glow", "normal", [], "Fly over a drawn land", "Two thumbs fly over a drawn valley, coast or city. It is a game and shows no real place."),
    ("routeFilm", "film2", "glow", "normal", ["travel", "travelTrips"], "Trip as a film", "A planned trip as a flight, day by day, with the stops people wrote. The land is drawn and only follows the kind of stop."),
]
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("chatCinema", "cinemaPace", "sp", "Chat as a film: pace (%)", "int", 100, "People can change it.", _P, 100),
    ("chatCinema", "cinemaBars", "bars", "Chat as a film: film bars", "bool", True, "People can switch it off.", {}, 0),
    ("chatCinema", "cinemaRain", "rain", "Chat as a film: rain on the window", "bool", True, "People can switch it off.", {}, 0),
    ("roundTable", "roundFollow", "auto", "Round table: turns to the speaker", "bool", True, "People can switch it off.", {}, 0),
    ("roundTable", "roundLamp", "lamp", "Round table: light of the lamp (%)", "int", 100, "People can change it.", {"min": 30, "max": 150}, 100),
    ("nightOut", "nightDinner", "d", "Free hours: minutes for dinner", "int", 60, "People can change it.", {"min": 30, "max": 90}, 1),
    ("nightOut", "nightFilm", "f", "Free hours: minutes for the film", "int", 150, "People can change it.", {"min": 90, "max": 180}, 1),
    ("nightOut", "nightRideHome", "r", "Free hours: minutes for the ride home", "int", 30, "People can change it.", {"min": 10, "max": 90}, 1),
    ("typedAlive", "alivePace", "sp", "Typed alive: playback speed (%)", "int", 100, "People can change it.", {"min": 50, "max": 200}, 100),
    ("bubbleStuff", "stuffWobble", "sq", "Messages of glass and wood: wobble (%)", "int", 35, "People can change it.", {"min": 0, "max": 100}, 100),
    ("bubbleStuff", "stuffByWords", "auto", "Messages of glass and wood: chosen from the words", "bool", True, "Off = one after the other.", {}, 0),
    ("touchSync", "touchSecs", "s", "Touch together: tenths of a second until it opens", "int", 36, "20 to 80.", {"min": 20, "max": 80}, 10),
    ("litWindows", "windowsRain", "rain", "Lit windows: rain", "bool", True, "People can switch it off.", {}, 0),
    ("tripGlobe", "globeSway", "sp", "My trips on a globe: how much it sways (%)", "int", 40, "0 = it stands still.", {"min": 0, "max": 150}, 100),
    ("tripGlobe", "globeClose", "near", "My trips on a globe: flies close to the trip", "bool", True, "Off = the whole planet.", {}, 0),
    ("dreamPlace", "dreamHour", "hr", "A place by feeling: hour of the day, in tenths", "int", 174, "174 = twenty-four minutes past five in the evening.", {"min": 50, "max": 210}, 10),
    ("goldenSeat", "goldenClouds", "sp", "The golden window seat: speed of the clouds (%)", "int", 50, "People can change it.", {"min": 0, "max": 150}, 100),
    ("balconyView", "balconySide", "v", "A balcony at any hour: view", "enum", "Sea", "People can choose another.", {"options": ["Sea", "Hills", "City"]}, 0),
    ("balconyView", "balconyFloor", "fl", "A balcony at any hour: floor", "int", 12, "People can change it.", {"min": 2, "max": 30}, 1),
    ("dronePreview", "droneSpeed", "sp", "Fly over a drawn land: top speed (%)", "int", 100, "People can change it.", {"min": 50, "max": 200}, 100),
    ("dronePreview", "droneLand", "pl", "Fly over a drawn land: which land", "enum", "Valley", "People can choose another.", {"options": ["Valley", "Coast", "City"]}, 0),
    ("routeFilm", "filmStartHour", "hr", "Trip as a film: hour each day starts, in tenths", "int", 65, "65 = half past six in the morning.", {"min": 50, "max": 180}, 10),
    ("routeFilm", "filmDaySecs", "sec", "Trip as a film: seconds for a day, in tenths", "int", 36, "People can change it.", {"min": 20, "max": 80}, 10),
]
IN_PLACE = ("chatCinema", "roundTable", "nightOut", "bubbleStuff", "touchSync", "litWindows")      # they open inside a chat, a call, the plan of a group or the friends page, under what locks those; no way in for RAJI
WORDS = {
    "typedAlive": ("typed alive", "typing replay"),
    "tripGlobe": ("trip globe", "trips on a globe"), "dreamPlace": ("dream place", "place by feeling"), "goldenSeat": ("golden seat", "window seat"),
    "balconyView": ("balcony view",), "dronePreview": ("drone game", "fly a drone"), "routeFilm": ("route film", "trip film"),
}
