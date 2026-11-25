"""Admin switches for add-on batch 13 (Glow) — merged into user_app.SETTINGS."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.glow.curiousCorner", "glow", "Add-on: Curious Corner (community Q&A with tags, best answers and points)", "bool", True, True),
    _s("addons.glow.curiousQuestionsPerDay", "glow", "Curious Corner: questions each person can ask per day", "int", 5, True, min=1, max=50),
    _s("addons.glow.curiousBestPoints", "glow", "Curious Corner: points for each best answer", "int", 10, True, min=1, max=1000),
    _s("addons.glow.wanderLists", "glow", "Add-on: Wander Lists (curated ordered lists of places people can follow)", "bool", True, True),
    _s("addons.glow.wanderListMaxStops", "glow", "Wander Lists: most stops in one list", "int", 15, True, min=2, max=50),
    _s("addons.glow.tongueSwap", "glow", "Add-on: Tongue Swap (find language exchange buddies)", "bool", True, True),
    _s("addons.glow.tongueSwapRequestsPerDay", "glow", "Tongue Swap: buddy requests each person can send per day", "int", 10, True, min=1, max=100),
    _s("addons.glow.lendAHand", "glow", "Add-on: Lend-a-Hand (volunteering needs, sign-ups, organiser confirms)", "bool", True, True),
    _s("addons.glow.lendAHandMaxSlots", "glow", "Lend-a-Hand: most volunteer slots per need", "int", 50, True, min=1, max=500),
]
