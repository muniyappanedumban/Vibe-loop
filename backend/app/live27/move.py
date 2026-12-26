"""Live engines: people who move (E115, E116, E122). Our own invented, dressed 3D people stand, talk, work and dance; drawn on the phone by assets/live/g_move.js from the numbers in
assets/eye/body_fit.mjs and the bodies in assets/live/p. The words somebody types stay on the phone. Which people and which movements are offered: defaults.avatar.people, .moves and .moveTwo (two people in one picture).
The head of the person's own avatar on a body: defaults.avatar.moveOwn, my_avatar.py; it needs features.myAvatar and is only for the person alone. The voice in a saved film: defaults.avatar.moveSound."""
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    ("avatarMove", "move", "both", "normal", ["avatarMaker", "avatarPeople"], "Moving 3D people", "One or two invented 3D people walk, talk, work or dance, and say typed words with moving lips."),
]
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("avatarMove", "movePlace", "bg", "Moving 3D people: place", "enum", "Studio", "People can choose another. On a festival day of their state the place that fits stands first in their list; nothing is chosen for them.", {"options": ["Studio", "Sunset", "Night", "Garden", "Party", "Lamps", "Flowers", "Lanterns", "Snow"]}, 0),
    ("avatarMove", "moveNear", "nr", "Moving 3D people: how near", "enum", "Whole", "People can choose another.", {"options": ["Whole", "Half", "Face"]}, 0),
    ("avatarMove", "moveCamera", "cm", "Moving 3D people: camera", "enum", "Slow", "Slow: sways a little. Round: goes all the way round.", {"options": ["Slow", "Still", "Round"]}, 0),
    ("avatarMove", "moveLight", "li", "Moving 3D people: light", "enum", "Day", "People can choose another.", {"options": ["Day", "Studio", "Evening"]}, 0),
    ("avatarMove", "moveSpeed", "sp", "Moving 3D people: speed (%)", "int", 100, "People can change it.", {"min": 50, "max": 160}, 100),
    ("avatarMove", "moveBeat", "bt", "Moving 3D people: beats a minute of the dances", "int", 112, "The dances keep this beat by themselves at speed 100; the speed makes them quicker or slower.", {"min": 60, "max": 180}, 1),
    ("avatarMove", "moveEach", "ea", "Moving 3D people: seconds for each movement", "int", 4, "Always whole rounds, so it may be a little more or less.", {"min": 2, "max": 10}, 1),
    ("avatarMove", "moveHair", "sw", "Moving 3D people: long hair swings", "bool", True, "People can switch it off.", {}, 0),
]
IN_PLACE = ()
WORDS = {"avatarMove": ("moving people", "dancing person", "3d person who talks")}
