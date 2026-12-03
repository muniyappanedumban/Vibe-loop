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
FUNCTIONS: dict[str, dict] = {"skillSwap": _SESSION}
