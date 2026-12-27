"""My 3D person (owner 27 Dec 2026, LoopVib15): the switch, the admin values and the RAJI words of me3d_page.py. Pure data, no app imports,
so config_resolver, feature_registry, user_app and rji_chat can read it at start-up."""
KEY = "me3d"
NEW_KEYS = [KEY]
META_ROWS = {KEY: ("star", "LoopVib15", "normal", [])}
PEOPLE = ['aditya', 'aparna', 'arjun', 'ayesha', 'bikram', 'chitra', 'dev', 'diya', 'faiz', 'gurbaaz', 'harman', 'imli', 'ishaan', 'jiya', 'joel', 'kabir', 'kavya', 'malar', 'meera', 'nandini', 'nila', 'noor', 'pema', 'raghav', 'riya', 'rohan', 'rukmini', 'sana', 'simran', 'surya', 'tara', 'tenzin', 'vetri', 'yash', 'zoya', 'zuala']      # the 36 bodies in assets/me3d/people, by id
# (path, module, label, kind, default, help, more): user_app.SETTINGS reads them like the live engines' values. Owner 28 Dec: which bodies are offered, the first one, and whether people may hide the part for themselves.
SETTINGS = [
    ("defaults.social.me3dPeople", "glow", "My 3D person: the people offered", "multi", list(PEOPLE), "features.me3d: only the ticked people are on the page; none ticked = all 36.", {"options": list(PEOPLE)}),
    ("defaults.social.me3dFirst", "glow", "My 3D person: the one shown first", "enum", "meera", "features.me3d: who stands on the page when it opens. If that person is not offered, the first offered one.", {"options": list(PEOPLE)}),
    ("defaults.social.me3dMine", "glow", "My 3D person: people may hide it for themselves", "bool", True, "features.me3d: a person can take the row out of their own list; the choice stays on their phone.", {}),
]
WORDS = {KEY: ("my 3d person", "3d person", "3d people", "3d avatar", "moving person")}      # RAJI: these words open the page, only while the switch is on
