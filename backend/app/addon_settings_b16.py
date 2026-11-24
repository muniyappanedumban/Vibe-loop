"""Admin switches for add-on batch 16 (Hush · Everyday together) — merged into user_app.SETTINGS."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.hush.recipeSwap", "hush", "Add-on: Recipe Swap Chat (share recipe cards into chats; members save them)", "bool", True, True),
    _s("addons.hush.recipeSwapPerDay", "hush", "Recipe Swap Chat: most recipes one person can share per day", "int", 20, True, min=1, max=200),
    _s("addons.hush.workoutPair", "hush", "Add-on: Workout Log Pair (two friends log workouts; weekly totals side by side)", "bool", True, True),
    _s("addons.hush.workoutLogsPerDay", "hush", "Workout Log Pair: most workouts one person can log per day", "int", 10, True, min=1, max=50),
    _s("addons.hush.workoutNudgesPerDay", "hush", "Workout Log Pair: most nudges one person can send per chat per day", "int", 3, True, min=0, max=20),
    _s("addons.hush.packingKits", "hush", "Add-on: Packing Kits (reusable packing templates shared as chat checklists)", "bool", True, True),
    _s("addons.hush.packingKitsMax", "hush", "Packing Kits: most saved kits per person", "int", 20, True, min=1, max=100),
    _s("addons.hush.packingItemsMax", "hush", "Packing Kits: most items per kit / list", "int", 80, True, min=5, max=200),
    _s("addons.hush.moodWeather", "hush", "Add-on: Mood Weather (daily sunny-to-stormy mood + group forecast)", "bool", True, True),
    _s("addons.hush.nightQuestion", "hush", "Add-on: Question of the Night (nightly 1:1 conversation-starter; answers unlock together)", "bool", True, True),
    _s("addons.hush.nightQuestionFromHour", "hush", "Question of the Night: local hour the question opens (closes 05:00)", "int", 19, True, min=0, max=23),
    _s("addons.hush.lostFound", "hush", "Add-on: Lost & Found Board (group lost / found posts with status)", "bool", True, True),
    _s("addons.hush.lostFoundOpenMax", "hush", "Lost & Found Board: most open posts per person per group", "int", 30, True, min=1, max=200),
]
