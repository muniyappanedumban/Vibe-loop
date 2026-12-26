"""Live engines: the festival scene. The same shapes as in engines27.py; drawn by assets/live/g_fest.js from the catalogue (festival_looks.py), without a god, a holy word or a face."""
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    ("festivalScene", "fest", "both", "normal", ["festivalLooks"], "Festival scene", "The festival of the day drawn stroke by stroke, with its greeting, your name and your photo if you like."),
]
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("festivalScene", "festivalDrawSpeed", "sp", "Festival scene: how fast it is drawn (%)", "int", 100, "People can change it.", {"min": 30, "max": 200}, 100),
    ("festivalScene", "festivalNameOn", "nm", "Festival scene: the person's name on it", "bool", True, "People can switch it off.", {}, 0),
]
IN_PLACE = ()      # they open inside another part of the app: no page of their own, no way in for RAJI
WORDS = {"festivalScene": ("festival scene", "festival card")}
