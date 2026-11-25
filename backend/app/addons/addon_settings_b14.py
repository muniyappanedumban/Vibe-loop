"""Admin switches for add-on batch 14 (merged into user_app.SETTINGS)."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.hush.nightOwl", "hush", "Add-on: Night Owl Mode (hold chat pushes in a quiet window, digest after)", "bool", True, True),
    _s("addons.hush.nightOwlMaxHours", "hush", "Night Owl Mode: longest quiet window (hours)", "int", 14, True, min=1, max=23),
    _s("addons.hush.groupRoles", "hush", "Add-on: Group Roles (admin-given role labels in group chats)", "bool", True, True),
    _s("addons.hush.groupRolesMax", "hush", "Group Roles: most role holders per group", "int", 30, True, min=1, max=500),
    _s("addons.hush.shopList", "hush", "Add-on: Shared Shopping List (chat list with quantities + who bought)", "bool", True, True),
    _s("addons.hush.shopListMaxItems", "hush", "Shared Shopping List: most open items per chat", "int", 100, True, min=5, max=300),
    _s("addons.hush.deadlinePolls", "hush", "Add-on: Polls with Deadlines (auto-close + result in chat)", "bool", True, True),
    _s("addons.hush.deadlinePollMaxDays", "hush", "Polls with Deadlines: furthest deadline (days)", "int", 14, True, min=1, max=60),
    _s("addons.hush.voiceNoteNotes", "hush", "Add-on: Voice Note Notes (written summary on your own voice notes)", "bool", True, True),
    _s("addons.hush.voiceNoteNoteMaxChars", "hush", "Voice Note Notes: longest summary (characters)", "int", 500, True, min=50, max=1000),
    _s("addons.hush.chatStreak", "hush", "Add-on: Chat Streak (days in a row both people messaged)", "bool", True, True),
]
