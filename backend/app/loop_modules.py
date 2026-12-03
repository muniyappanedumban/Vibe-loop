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
