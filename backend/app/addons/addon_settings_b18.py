"""How long the sensitive add-ons keep what people wrote (addon_safety.sweep). 0 = until somebody deletes it."""
from .addon_settings_b9 import _s

SETTINGS: list[dict] = [
    _s("addons.keepMoodDays", "hush", "Mood Weather and Check-in Circle: days kept (0 = always; the app shows 7)", "int", 0, True, min=0, max=3650),
    _s("addons.keepConfessionDays", "hush", "Confession Box: days a note is kept (0 = always)", "int", 0, True, min=0, max=3650),
    _s("addons.keepNodDays", "glow", "Neighbour Nod: days an area and a nod are kept (0 = always)", "int", 0, True, min=0, max=3650),
]
