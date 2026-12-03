"""Admin switches for add-on batch 10 (Glow: Sunrise Notes, Remix Relay, Neighbour Nod, Creator Polls Board, Compliment Cards, Event Countdowns)."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.glow.sunriseNotes", "glow", "Add-on: Sunrise Notes (note scheduled for tomorrow's sunrise, shown 24h)", "bool", True, True),
    _s("addons.glow.sunriseNotesPending", "glow", "Sunrise Notes: notes waiting or live at once", "int", 2, True, min=1, max=10),
    _s("addons.glow.remixRelay", "glow", "Add-on: Twist Relay (chain story, one line per person)", "bool", True, True),
    _s("addons.glow.remixRelayMaxLinks", "glow", "Twist Relay: most links an owner can set", "int", 20, True, min=2, max=100),
    _s("addons.glow.neighbourNod", "glow", "Add-on: Neighbour Nod (adults who set the same area see each other; a nod shows when it is mutual)", "bool", True, True),
    _s("addons.glow.neighbourNodsPerDay", "glow", "Neighbour Nod: nods per day", "int", 5, True, min=1, max=50),
    _s("addons.glow.creatorPollsBoard", "glow", "Add-on: Creator Polls Board (pinned community questions + outcome notes)", "bool", True, True),
    _s("addons.glow.creatorPollsMaxPinned", "glow", "Creator Polls Board: open questions a creator can pin", "int", 3, True, min=1, max=10),
    _s("addons.glow.complimentCards", "glow", "Add-on: Compliment Cards (template cards to friends, optional profile shelf)", "bool", True, True),
    _s("addons.glow.complimentCardsPerDay", "glow", "Compliment Cards: cards a person can send per day", "int", 5, True, min=1, max=50),
    _s("addons.glow.complimentShelfMax", "glow", "Compliment Cards: cards shown on a profile shelf", "int", 12, True, min=1, max=50),
    _s("addons.glow.eventCountdowns", "glow", "Add-on: Event Countdowns (public countdowns, subscribers get a push the day before)", "bool", True, True),
    _s("addons.glow.eventCountdownsMax", "glow", "Event Countdowns: upcoming countdowns per person", "int", 10, True, min=1, max=50),
]
