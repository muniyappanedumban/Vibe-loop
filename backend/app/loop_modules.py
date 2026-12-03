"""R155 (owner, 3 Dec): the 21 Hush & Glow modules. One switch each (features.<key>) with a Hush and a Glow side, all OFF. No imports:
config_resolver and feature_registry both read this list."""

MODULES = {   # key: (name, built on the add-on that is already there)
    "companionMatch": ("Activity Companion", "Meetup Board"), "tripCircles": ("Live Trip Circles", "Trip Planner"),
    "lifeSync": ("LifeSync", "Chore Rotation"), "skillSwap": ("SkillSwap", "Skill Swap Board"), "helpLoop": ("HelpLoop", None),
    "decisionHub": ("DecisionHub", "Polls with Deadlines"), "loopMarket": ("LoopMarket", None), "eventPulse": ("EventPulse", "Hood events"),
    "focusRooms": ("FocusRooms", "Study Sprint"), "localLoop": ("LocalLoop", "Local Pulse"), "queueLive": ("QueueLive", "Service bookings"),
    "splitNow": ("SplitNow", "Shared Budget"), "findBack": ("FindBack", "Lost & Found Board"), "loopServices": ("Loop Services", "Service bookings"),
    "liveCart": ("LiveCart", "Shop tags"), "safeCircle": ("SafeCircle", "Silent Check"), "approveFlow": ("ApproveFlow", None),
    "shiftConnect": ("ShiftConnect", "Hiring"), "reuseLoop": ("ReuseLoop", None), "learnLive": ("LearnLive", "Creator Office Hours"),
    "volunteerNow": ("VolunteerNow", "Lend-a-Hand"),
}

# The parts of a module an admin switches one by one (feature_center functions: what nobody switched on is off). A module is here once it is built.
_SESSION = {"video": "Video sessions", "audio": "Audio sessions", "inPerson": "Sessions in person (strangers can meet; adults only)",
            "anyHost": "People who aren't verified can publish in Glow", "noReview": "Publish in Glow without staff approval"}
_SESSION |= {"tasks": "Tasks and materials"}
# Kinds of activity; each is a function of its own ("kind_<key>"), so staff open them one by one. A module without kinds has none to choose.
KINDS = {"companionMatch": {"trek": "Trekking", "photo": "Photography", "sights": "Sightseeing", "food": "Food", "sport": "Sports", "culture": "Culture"},
         "eventPulse": {"talk": "Talks", "music": "Music", "workshop": "Workshops", "community": "Community"},
         "volunteerNow": {"nature": "Nature", "teach": "Teaching", "health": "Health", "animals": "Animals", "elders": "Older people", "relief": "Relief work"}}
SESSION_MODULES = ("skillSwap", "companionMatch", "eventPulse", "focusRooms", "learnLive", "volunteerNow")
ORG_HOSTS = ("volunteerNow",)      # in Glow only a verified organisation publishes; "anyHost" doesn't lift it
FUNCTIONS: dict[str, dict] = {m: {**{k: v for k, v in _SESSION.items() if not (m in ORG_HOSTS and k == "anyHost")}, **{f"kind_{k}": v for k, v in KINDS.get(m, {}).items()}} for m in SESSION_MODULES}
