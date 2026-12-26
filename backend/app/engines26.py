"""The new engines the owner approved on 26 Dec 2026 (page Wr1VaNfoFSgx7t5hCeY3Vw), tab vibeloop9. Pure data, no imports, so config_resolver and
feature_registry can both read it. Every switch is OFF. Admin control is the existing Feature Center (on/off, one person, age, state or city, plan, phone,
holds, undo), and a person may switch each one off for themselves. Batch 1 runs on the phone: no server work, no paid service, nothing about the person is sent.
(key, module, kind, needs, name, line). `needs` are switches that must be on too: the part extends them and builds no second copy."""
ENGINES = [
    ("privateGuard", "both", "safety", [], "Private number check", "Before a message, comment or post goes, the phone spots a card, Aadhaar or PAN number or a one-time code and offers to hide it. Nothing is sent to us to check."),
    ("touchMessages", "hush", "normal", [], "Touch messages", "A heartbeat, a knock, a hug, rain or a wave. The other person sees it move, and on Android feels it when they tap, if their vibration is on. Both need the newest app."),
    ("stickerBounce", "hush", "normal", [], "Bouncing stickers", "Stickers that fall, bounce and pile up inside the chat bubble. A tap throws them up again, to the side the phone leans. Both need the newest app."),
    ("kolamMaker", "both", "normal", [], "Kolam maker", "Draws a new dot kolam each time, in one line, or the one that belongs to a name. To post, save or send in a chat, where it draws itself. Made on the phone."),
    ("beatMaker", "both", "normal", [], "Beat maker", "Taps on a grid make an original loop of drum, tabla, shaker and flute. A friend can play it in the chat, change it and send it back. Made on the phone."),
    # batch 2: with the server
    ("fairDraw", "glow", "normal", [], "Free draws under a post", "A creator gives something away. Entering is always free, and anybody can check on their own phone that nobody chose the winner. Adults only. Open it state by state."),
    ("fairQueue", "core", "normal", ["shop", "shopFlash"], "Waiting room for flash sales", "Everybody who comes before the sale starts has the same chance, and a few people at a time get their turn to buy at the sale price."),
    ("stockForecast", "core", "normal", ["shop"], "Stock forecast", "Tells a store which products will run out, on which day and why, from its own sales, its closed days and the festivals of its state."),
    ("pathStats", "glow", "normal", ["loopPaths"], "Which way people choose", "The creator of a choose-what-happens-next story sees its map and how many people took each way. Only numbers, never who."),
    ("streetIssues", "both", "normal", [], "Street problems", "A broken street light, a hole in the road, rubbish or a leak, with a photo. People of the town say they see it too, and later that it is repaired. The app writes a message for the office in charge."),
    ("townWall", "glow", "normal", [], "Town wall", "One picture that a whole town makes together: everybody puts a few coloured tiles on it each day. You start a wall, choose its size and its last day, and can wipe a corner."),
    ("gameMaker", "both", "normal", ["chatGames"], "Game maker", "People make a small game without code: catch, jump, tap fast or a quiz race, with drawn figures or their own photos, and share it in a chat or on Glow."),
    ("stepDown", "core", "high", [], "Rest heavy parts under strain", "When the servers are busy, heavy parts rest in the order you set and come back when it is calm. Chats, calls and payments never rest."),
    ("whatIf", "core", "normal", [], "What would this switch do?", "Before you turn a switch on, it shows about how many people would get it, in which states, and how much work it brings. It only reads."),
    ("ifThen", "core", "high", [], "Rules in plain words", "Write a rule without code: when something happens too often, tell these staff, put it on the risk desk or hold the payouts. Every rule is tested on the last 30 days first."),
]
NEW_KEYS = [e[0] for e in ENGINES]
META_ROWS = {e[0]: (e[1], "vibeloop9", e[2], e[3]) for e in ENGINES}
LINES = {e[0]: {"name": e[4], "line": e[5]} for e in ENGINES}

# What the engines keep in kv. When an account is erased (erase_extra.py): rows with the person in the key, rows of their posts, rows that name them.
BY_PERSON = {"fairdrawin": "that they took part in a draw", "shoproomin": "their place in the line of a flash sale", "postpathpick": "which way they chose in a story", "streetsay": "what they said about a street problem", "streetday": "how many street problems they reported today",
             "wallday": "how many tiles they put on a wall today", "madegamescore": "their best score in a game a friend made"}
BY_POST = {"fairdraw": "the draw under their post", "fairdrawno": "the words of that draw", "postpathpick": "which ways people chose under their post"}
BY_OWNER = {"fairdraw": "by", "street": "by", "walltile": "by", "madegame": "by", "madegamescore": "by"}
# What a person's download gives (export_kv.py): (where their rows are, the fields)
GIVEN = {"fairdraw": (["=by"], ("prize", "ends", "at", "state")), "fairdrawin": (["*:{u}"], ("n", "at")), "postpathpick": (["*:{u}"], ("to", "at")), "street": (["=by"], ("kind", "words", "place", "photo", "lat", "lng", "at", "state")), "streetsay": (["*:{u}"], ("what", "at")),
         "madegame": (["=by"], ("title", "kind", "hero", "thing", "bad", "look", "speed", "secs", "asks", "at")), "madegamescore": (["=by"], ("best", "at")), "shoproomin": (["*:{u}"], ("at", "used"))}
LEFT = {"how many street reports and wall tiles they made today, and who put a tile on a wall that is still open (a colour and a place on the picture)": "streetday wallday walltile"}
# The numbers the admin may change (user_app.py, Admin -> App settings): path, section, words, usual, least, most
LIMITS = [("limits.fairDrawDays", "glow", "Free draws: longest time a draw runs (days)", 14, 1, 60), ("limits.fairDrawMost", "glow", "Free draws: most people in one draw", 5000, 10, 100_000), ("limits.fairDrawOpen", "glow", "Free draws: how many one person runs at a time", 2, 1, 20),
          ("limits.fairQueueMost", "global", "Waiting room: most people in one line", 20_000, 10, 500_000), ("limits.fairQueueAgeHours", "global", "Waiting room: how old an account must be (hours)", 24, 0, 720), ("limits.stockWarnDays", "global", "Stock forecast: how many days ahead a store is told", 10, 2, 30),
          ("limits.streetDay", "global", "Street problems: reports one person can make in a day", 5, 1, 50), ("limits.streetFixedFrom", "global", "Street problems: how many people must say it is repaired", 3, 1, 50), ("limits.wallTilesDay", "glow", "Town wall: tiles for each person in a day", 10, 1, 500),
          ("limits.madeGames", "global", "Game maker: games one person can keep", 20, 1, 200)]
# The modules whose sweep() the clock calls (ideas26_clock.py)
CLOCK = ("fair_draw", "fair_queue", "stock_ahead", "street_issues", "town_mural", "step_down", "if_then")
