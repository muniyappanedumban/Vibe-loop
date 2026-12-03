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
_SESSION |= {"tasks": "Tasks and materials", "alerts": "People can ask to hear about new ones"}
# Kinds of activity; each is a function of its own ("kind_<key>"), so staff open them one by one. A module without kinds has none to choose.
KINDS = {"companionMatch": {"trek": "Trekking", "photo": "Photography", "sights": "Sightseeing", "food": "Food", "sport": "Sports", "culture": "Culture"},
         "eventPulse": {"talk": "Talks", "music": "Music", "workshop": "Workshops", "community": "Community"},
         "volunteerNow": {"nature": "Nature", "teach": "Teaching", "health": "Health", "animals": "Animals", "elders": "Older people", "relief": "Relief work"},
         "shiftConnect": {"shop": "Shop", "food": "Food service", "event": "Events", "delivery": "Delivery", "office": "Office"}}
SESSION_MODULES = ("skillSwap", "companionMatch", "eventPulse", "focusRooms", "learnLive", "volunteerNow", "shiftConnect", "liveCart", "tripCircles", "lifeSync")
GLOW_ONLY = ("lifeSync", "splitNow", "approveFlow")      # here only their public side; the Hush side works inside a chat (loop_chat.py)
ORG_HOSTS = ("volunteerNow", "shiftConnect", "liveCart")      # in Glow only a verified organisation publishes; "anyHost" doesn't lift it
FUNCTIONS: dict[str, dict] = {m: {**{k: v for k, v in _SESSION.items() if not (m in ORG_HOSTS and k == "anyHost")}, **{f"kind_{k}": v for k, v in KINDS.get(m, {}).items()}} for m in SESSION_MODULES}

# Modules on shared posts (loop_posts.py)
POST_TYPES = {"helpLoop": {"need": "Needs help", "offer": "Offers help"}, "loopMarket": {"sell": "For sale", "swap": "To swap", "give": "To give away"},
              "findBack": {"lost": "Lost", "found": "Found"}, "reuseLoop": {"give": "To collect", "take": "Collects"}, "loopServices": {"need": "Service needed"},
              "localLoop": {"notice": "Announcement", "tip": "Recommendation", "issue": "Problem"}, "decisionHub": {"poll": "Poll"},
              "splitNow": {"tip": "Money tip", "goal": "Saving challenge"}, "approveFlow": {"apply": "Open for applications"}}
VOTES = ("decisionHub",)      # a reply is a vote: nobody sees whose
TALKS = ("localLoop", "splitNow")      # people answer, nobody is chosen
QUOTES = ("loopServices",)      # only verified professionals and organisations answer, with a price
POST_MODULES = tuple(POST_TYPES)
KINDS |= {"helpLoop": {"tech": "Phones and computers", "study": "Study", "home": "At home", "errand": "Errands", "advice": "Advice"},
          "loopMarket": {"home": "Home", "books": "Books", "phones": "Phones and computers", "clothes": "Clothes", "sport": "Sports", "other": "Other"},
          "findBack": {"phone": "Phone", "bag": "Bag", "keys": "Keys", "papers": "Documents", "pet": "Pet", "other": "Other"},
          "reuseLoop": {"paper": "Paper", "plastic": "Plastic", "metal": "Metal", "glass": "Glass", "ewaste": "Electronics", "cloth": "Clothes", "furniture": "Furniture"},
          "loopServices": {"repair": "Repairs", "clean": "Cleaning", "tutor": "Tutoring", "beauty": "Beauty", "move": "Moving", "tech": "Phones and computers", "event": "Events"},
          "localLoop": {"general": "General", "roads": "Roads and water", "shops": "Shops and food", "events": "Events", "safety": "Safety"},
          "decisionHub": {"community": "Community", "study": "Study", "plans": "Plans", "fun": "Fun"},
          "splitNow": {"home": "Home", "trips": "Trips", "study": "Study"}, "approveFlow": {"community": "Community", "event": "Events", "grant": "Support and grants"}}
FUNCTIONS |= {m: {"photos": "Photos", "alerts": "People can ask to hear about new ones", "anyHost": "People who aren't verified can publish in Glow", "noReview": "Publish in Glow without staff approval",
                  **{f"kind_{k}": v for k, v in KINDS[m].items()}} for m in POST_MODULES}
FUNCTIONS["decisionHub"]["discussion"] = "Discussion under a poll"
FUNCTIONS["learnLive"]["quizzes"] = "Quizzes in a live session"
FUNCTIONS["shiftConnect"]["swaps"] = "People can ask for somebody else to take their shift"
FUNCTIONS |= {"queueLive": {}, "safeCircle": {}}      # built; nothing inside to switch one by one
