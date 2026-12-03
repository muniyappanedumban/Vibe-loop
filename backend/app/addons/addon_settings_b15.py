"""Admin switches for add-on batch 15 (merged into user_app.SETTINGS)."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.hush.expenseCards", "hush", "Add-on: Expense Cards (payee cards with UPI IDs shared in chats)", "bool", True, True),
    _s("addons.hush.expenseCardsMax", "hush", "Expense Cards: most cards per person", "int", 10, True, min=1, max=50),
    _s("addons.hush.houseRules", "hush", "Add-on: House Rules (group rules + acknowledgements)", "bool", True, True),
    _s("addons.hush.houseRulesMax", "hush", "House Rules: most rules per group", "int", 20, True, min=1, max=50),
    _s("addons.hush.placeNoteDrop", "hush", "Add-on: Place Note Drop (short-lived 'I'm here until…' notes, no maps)", "bool", True, True),
    _s("addons.hush.placeNoteMaxHours", "hush", "Place Note Drop: longest a note stays up (hours)", "int", 12, True, min=1, max=24),
    _s("addons.hush.countdownTogether", "hush", "Add-on: Countdown Together (shared countdowns + push at zero)", "bool", True, True),
    _s("addons.hush.countdownMaxDays", "hush", "Countdown Together: furthest target (days)", "int", 365, True, min=1, max=1000),
    _s("addons.hush.countdownsPerChat", "hush", "Countdown Together: most running countdowns per chat", "int", 10, True, min=1, max=100),
    _s("addons.hush.wakeUpBuddy", "hush", "Add-on: Wake-up Buddy (wake-up pings to friends + on-time streaks). While it is off, wake-ups already set don't ring", "bool", True, True),
    _s("addons.hush.wakePerDay", "hush", "Wake-up Buddy: most wake-ups one person can set per day", "int", 10, True, min=1, max=100),
    _s("addons.hush.wakeGraceMinutes", "hush", "Wake-up Buddy: minutes after the ping that still count as on time", "int", 15, True, min=1, max=120),
    _s("addons.hush.gratitudeRound", "hush", "Add-on: Gratitude Round (weekly appreciation round in group chats)", "bool", True, True),
]
