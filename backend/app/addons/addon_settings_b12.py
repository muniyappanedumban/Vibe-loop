"""Admin switches for add-on batch 12 (merged into user_app.SETTINGS)."""
def _s(path, module, label, type, default, enforced=False, help="", **kw):
    return {"path": path, "module": module, "label": label, "type": type, "default": default, "enforced": enforced, "help": help, **kw}

SETTINGS: list[dict] = [
    _s("addons.glow.fitCheck", "glow", "Add-on: Fit Check (outfit photo + items, rated on style / colour / vibe)", "bool", True, True),
    _s("addons.glow.fitCheckMaxItems", "glow", "Fit Check: most items listed per outfit", "int", 8, True, min=1, max=20),
    _s("addons.glow.studyNotes", "glow", "Add-on: Study Notes Exchange (notes shared with followers; save + upvote)", "bool", True, True),
    _s("addons.glow.studyNotesPerDay", "glow", "Study Notes Exchange: notes each person can share per day", "int", 10, True, min=1, max=100),
    _s("addons.glow.petCorner", "glow", "Add-on: Pet Corner (pet profiles, follows, Pet of the Week)", "bool", True, True),
    _s("addons.glow.petCornerMaxPets", "glow", "Pet Corner: most pet profiles per person", "int", 5, True, min=1, max=20),
    _s("addons.glow.localDeals", "glow", "Add-on: Local Deals Board (area deals with expiry, upvotes, reports)", "bool", True, True),
    _s("addons.glow.localDealsPerDay", "glow", "Local Deals Board: deals each person can share per day", "int", 5, True, min=1, max=50),
    _s("addons.glow.localDealsMaxDays", "glow", "Local Deals Board: longest a deal can run (days)", "int", 30, True, min=1, max=365),
    _s("addons.glow.localDealsHideAt", "glow", "Local Deals Board: reports that hide a deal for review", "int", 3, True, min=1, max=50),
    _s("addons.glow.dailyDoodle", "glow", "Add-on: Daily Doodle Prompt (word of the day, one drawing each)", "bool", True, True),
    _s("addons.glow.creatorMilestones", "glow", "Add-on: Creator Milestones (100 / 1k / 10k follower cards fans congratulate)", "bool", True, True),
]
