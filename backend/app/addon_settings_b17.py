"""Admin switches for add-on batch 17 (Hush) — merged into user_app.SETTINGS."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.hush.silentCheck", "hush", "Add-on: Silent Check (ask a friend 'are you ok?'; 'need help' alerts their helpers)", "bool", True, True),
    _s("addons.hush.silentCheckPerDay", "hush", "Silent Check: checks each person can send per day", "int", 10, True, min=1, max=100),
    _s("addons.hush.silentCheckMaxHelpers", "hush", "Silent Check: most helpers a person can pick", "int", 5, True, min=1, max=20),
    _s("addons.hush.sharedNotesPad", "hush", "Add-on: Shared Notes Pad (one shared text pad per chat, conflict-safe saves)", "bool", True, True),
    _s("addons.hush.notesPadMaxChars", "hush", "Shared Notes Pad: longest pad (characters)", "int", 5000, True, min=200, max=50000),
    _s("addons.hush.groupAnniversary", "hush", "Add-on: Group Anniversary (yearly reminder with group stats)", "bool", True, True),
    _s("addons.hush.pollOfPlans", "hush", "Add-on: Poll of Plans (vote on 2-4 meetup time slots)", "bool", True, True),
    _s("addons.hush.pollOfPlansMaxOpen", "hush", "Poll of Plans: most open polls per chat", "int", 10, True, min=1, max=50),
]
