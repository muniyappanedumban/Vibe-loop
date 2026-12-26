"""The new engines the owner approved on 26 Dec 2026 (page Wr1VaNfoFSgx7t5hCeY3Vw), tab vibeloop9. Pure data, no imports, so config_resolver and
feature_registry can both read it. Every switch is OFF. Admin control is the existing Feature Center (on/off, one person, age, state or city, plan, phone,
holds, undo), and a person may switch each one off for themselves. Batch 1 runs on the phone: no server work, no paid service, nothing about the person is sent.
(key, module, kind, needs, name, line). `needs` are switches that must be on too: the part extends them and builds no second copy."""
ENGINES = [
    ("privateGuard", "both", "safety", [], "Private number check", "The phone spots a card, Aadhaar, PAN or one-time code before a message, comment or post goes, and offers to hide it. We never see it."),
    ("touchMessages", "hush", "normal", [], "Touch messages", "A heartbeat, a knock, a hug, rain or a wave. The other person sees it move and can feel it on Android. Both need the newest app."),
    ("stickerBounce", "hush", "normal", [], "Bouncing stickers", "Stickers fall, bounce and pile up inside the chat bubble. A tap throws them up again. Both need the newest app."),
    ("kolamMaker", "both", "normal", [], "Kolam maker", "Draws a new dot kolam in one line, or the one that belongs to a name. To post, save or send in a chat. Made on the phone."),
    ("beatMaker", "both", "normal", [], "Beat maker", "Taps on a grid make an original loop of drum, tabla, shaker and flute. A friend can change it in the chat and send it back."),
    # batch 2: with the server
    ("fairDraw", "glow", "normal", [], "Free draws under a post", "A creator gives something away. Entering is free and anybody can check how the winner was drawn. Adults only, opened state by state."),
    ("fairQueue", "core", "normal", ["shop", "shopFlash"], "Waiting room for flash sales", "Everybody who comes before the sale starts has the same chance, and a few people at a time get their turn to buy at the sale price."),
    ("stockForecast", "core", "normal", ["shop"], "Stock forecast", "Tells a store which products will run out, on which day and why, from its own sales, its closed days and the festivals of its state."),
    ("pathStats", "glow", "normal", ["loopPaths"], "Which way people choose", "The creator of a choose-what-happens-next story sees its map and how many people took each way. Only numbers, never who."),
    ("streetIssues", "both", "normal", [], "Street problems", "A photo of a broken light, a hole in the road, rubbish or a leak. The town confirms it, and the app writes to the office in charge."),
    ("townWall", "glow", "normal", [], "Town wall", "One picture that a whole town makes, a few coloured tiles a day. Whoever starts it chooses its size and last day."),
    ("gameMaker", "both", "normal", ["chatGames"], "Game maker", "People make a small game without code: catch, jump, tap fast or a quiz race, and share it in a chat or on Glow."),
    ("stepDown", "core", "high", [], "Rest heavy parts under strain", "When the servers are busy, heavy parts rest in the order you set and come back when it is calm. Chats, calls and payments never rest."),
    ("whatIf", "core", "normal", [], "What would this switch do?", "Before you turn a switch on, it shows about how many people would get it, in which states, and how much work it brings. It only reads."),
    ("ifThen", "core", "high", [], "Rules in plain words", "A rule without code: when something happens too often, tell staff or hold payouts. It is tested on the last 30 days first."),
    # batch 3: tools, sky, study, pictures
    ("doodleSnap", "both", "normal", [], "Clean shapes and doodle stickers", "A circle or square drawn by hand becomes a clean one, and a doodle becomes a sticker. Worked out on the phone."),
    ("photoColours", "both", "normal", [], "Colours from a photo", "The colours of a photo become a person's look in the app, chats, profile or ad. The photo stays on the phone."),
    ("spinView", "core", "normal", ["shop"], "Turn it round", "A store takes 8 to 36 photos around a product and the buyer turns it. You choose the stores and check the photos first."),
    ("liveSky", "both", "normal", [], "The sky as it is now", "Sun, moon, stars and rain of this hour behind Home, My Day, trips and chats. Warnings come from your sky desk."),
    ("exploreFog", "glow", "normal", [], "My map in the mist", "The city map lies in mist and clears where the person has walked. The path stays on the phone, nobody else sees it."),
    ("starMap", "both", "normal", [], "Star map", "Hold the phone up and see the names of stars and planets, also the Indian ones. Works without internet."),
    ("spaceSaver", "both", "normal", [], "Make space on the phone", "Finds double, blurred and dark photos, old screenshots and big videos. The person chooses what goes; nothing is sent."),
    ("calmSounds", "both", "normal", [], "Calm sounds", "Rain, sea, night, tanpura and more, mixed by the person, with a timer that fades out. Works without internet."),
    ("mathSteps", "hush", "normal", [], "Maths in steps", "Type a sum or take a photo of it and see every step with the reason. The answer is reckoned, never guessed."),
    ("swaraTutor", "hush", "normal", [], "Swara tutor", "Sing Sa Re Ga Ma and see whether each note is right, with lessons in eight ragas. The voice is not kept or sent."),
    ("deckShare", "hush", "normal", ["flashcards"], "Shared study cards", "Study cards go to a friend or, after your staff looked, to everybody. You choose whether only checked teachers may."),
    ("soundAlert", "both", "normal", [], "Sound alerts for people hard of hearing", "While its page is open, the phone shows a smoke alarm, a crying baby or a door bell. Nothing is recorded. No safety device."),
    ("lowSignal", "both", "normal", [], "Light mode on a weak signal", "On a weak network pictures come small and videos wait for a tap. The person can always have it, or never."),
    ("pictureWords", "glow", "normal", [], "Pictures in words", "Says what is on a picture for people who use a screen reader. People can say it is wrong, the author can write their own."),
    ("editedSigns", "glow", "normal", [], "May be edited", "A picture with signs of an editing tool gets a quiet note. It is a hint, not a proof; the author can ask your staff."),
    # batch 4: the camera as an eye
    ("handSigns", "glow", "normal", [], "Hand signs in Videos", "A hand moved up brings the next video, an open palm stops it, a thumb up likes it. The picture stays on the phone."),
    ("poseCoach", "both", "normal", [], "Pose coach", "Counts squats and push-ups and says whether a yoga pose is right. The picture stays on the phone and is not kept."),
    ("handWrite", "both", "normal", [], "Write by hand", "Write one letter at a time with a finger and it becomes text, in seven Indian scripts and English. All on the phone."),
    ("nearbyMesh", "hush", "normal", [], "Nearby chat without internet", "Phones in the same Wi-Fi or hotspot chat without internet. Two codes join them, messages hop on. Nothing is kept."),
    ("liveWallpaper", "both", "normal", [], "Live wallpaper", "The home screen follows the time of day: the sky, an own photo or an own video. Moves on Android; a picture to save elsewhere."),
    ("buttonTips", "both", "normal", [], "Names of buttons", "A button with only a picture says its name: when the mouse rests on it, or when it is held on a phone. Buttons also answer the mouse."),
    ("knowIt", "both", "normal", [], "Know it", "Point the camera at a bird, a plant, an insect or a thing and read its name. It can be wrong. The picture stays on the phone."),
]
NEW_KEYS = [e[0] for e in ENGINES]
META_ROWS = {e[0]: (e[1], "vibeloop9", e[2], e[3]) for e in ENGINES}
LINES = {e[0]: {"name": e[4], "line": e[5]} for e in ENGINES}

# What the engines keep in kv. When an account is erased (erase_extra.py): rows with the person in the key, rows of their posts, rows that name them.
BY_PERSON = {"fairdrawin": "that they took part in a draw", "shoproomin": "their place in the line of a flash sale", "postpathpick": "which way they chose in a story", "streetsay": "what they said about a street problem", "streetday": "how many street problems they reported today",
             "wallday": "how many tiles they put on a wall today", "madegamescore": "their best score in a game a friend made", "decktake": "which study cards of others they took", "studyday": "how many study cards they answered today", "mathsphoto": "how many sums they photographed today",
             "photolook": "the colours they took from a photo", "signset": "whether they put the hidden mark on their pictures"}
BY_POST = {"fairdraw": "the draw under their post", "fairdrawno": "the words of that draw", "postpathpick": "which ways people chose under their post", "picnone": "that a post has no words from the server on its pictures"}
BY_OWNER = {"fairdraw": "by", "street": "by", "walltile": "by", "madegame": "by", "madegamescore": "by", "deck": "by", "spinview": "by", "picsigns": "by", "picwords": "by", "pichand": "uid", "picnone": "by"}
# What a person's download gives (export_kv.py): (where their rows are, the fields)
GIVEN = {"fairdraw": (["=by"], ("prize", "ends", "at", "state")), "fairdrawin": (["*:{u}"], ("n", "at")), "postpathpick": (["*:{u}"], ("to", "at")), "street": (["=by"], ("kind", "words", "place", "photo", "lat", "lng", "at", "state")), "streetsay": (["*:{u}"], ("what", "at")),
         "madegame": (["=by"], ("title", "kind", "hero", "thing", "bad", "look", "speed", "secs", "asks", "at")), "madegamescore": (["=by"], ("best", "at")), "shoproomin": (["*:{u}"], ("at", "used")),
         "deck": (["=by"], ("title", "subject", "cards", "public", "state", "at")), "decktake": (["*:{u}"], ("at",)), "photolook": (["{u}"], ("look", "pair", "places", "at")), "spinview": (["=by"], ("pictures", "state", "at")), "signset": (["{u}"], ("mark",)),
         "picsigns": (["=by"], ("signs", "state", "why", "at"))}
LEFT = {"how many street reports and wall tiles they made today, and who put a tile on a wall that is still open (a colour and a place on the picture)": "streetday wallday walltile",
        "how many study cards and sums they did today, the short code of the hidden mark (it only says that a picture is theirs) and the words the server read off their pictures (they stand under the post)": "studyday mathsphoto pichand picwords picnone"}
# The numbers the admin may change (user_app.py, Admin -> App settings): path, section, words, usual, least, most
LIMITS = [("limits.fairDrawDays", "glow", "Free draws: longest time a draw runs (days)", 14, 1, 60), ("limits.fairDrawMost", "glow", "Free draws: most people in one draw", 5000, 10, 100_000), ("limits.fairDrawOpen", "glow", "Free draws: how many one person runs at a time", 2, 1, 20),
          ("limits.fairQueueMost", "global", "Waiting room: most people in one line", 20_000, 10, 500_000), ("limits.fairQueueAgeHours", "global", "Waiting room: how old an account must be (hours)", 24, 0, 720), ("limits.stockWarnDays", "global", "Stock forecast: how many days ahead a store is told", 10, 2, 30),
          ("limits.streetDay", "global", "Street problems: reports one person can make in a day", 5, 1, 50), ("limits.streetFixedFrom", "global", "Street problems: how many people must say it is repaired", 3, 1, 50), ("limits.wallTilesDay", "glow", "Town wall: tiles for each person in a day", 10, 1, 500),
          ("limits.madeGames", "global", "Game maker: games one person can keep", 20, 1, 200),
          ("limits.doodleStrokes", "global", "Doodle stickers: most lines in one", 40, 5, 200), ("limits.photoContrast", "global", "Colours from a photo: how clearly words stand out (45 is the rule for easy reading, more is stronger)", 45, 45, 70), ("limits.spinPhotos", "global", "Turn it round: most photos of one product", 24, 8, 36),
          ("limits.spinStoreMB", "global", "Turn it round: room for one store (MB)", 300, 5, 20_000), ("limits.heatFrom", "global", "Sky: warn about heat from (°C)", 40, 30, 55), ("limits.airFrom", "global", "Sky: warn about bad air from (air number)", 200, 50, 500),
          ("limits.mistDays", "glow", "Map in the mist: days a place stays clear (0 = for ever)", 0, 0, 3650), ("limits.mistSquares", "glow", "Map in the mist: most squares kept on the phone", 20_000, 500, 100_000), ("limits.spacePhotos", "global", "Make space: photos looked at in one go", 600, 50, 5000),
          ("limits.spaceOldDays", "global", "Make space: how old a screenshot or big video must be (days)", 30, 1, 730), ("limits.calmHours", "global", "Calm sounds: longest time they play (hours)", 8, 1, 24), ("limits.mathsClass", "hush", "Maths: up to which class", 10, 1, 12), ("limits.mathsDay", "hush", "Maths: sums a person can open in a day", 30, 1, 500),
          ("limits.mathsPhotos", "hush", "Maths: photos of sums a person can send in a day (0 = none)", 10, 0, 200), ("limits.studyDay", "hush", "Study cards: answers a person can give in a day", 300, 10, 5000), ("limits.deckCards", "hush", "Study cards: most cards in a shared set", 200, 5, 1000), ("limits.deckEach", "hush", "Study cards: sets one person can share", 30, 1, 300),
          ("limits.lowSignalMs", "global", "Light mode: an answer slower than this counts as weak (milliseconds)", 2500, 500, 10_000), ("limits.lightPicture", "global", "Light mode: width of the small pictures (points)", 240, 120, 720), ("limits.wordsPerRun", "glow", "Pictures in words: pictures read every half minute (0 = only when somebody asks)", 12, 0, 200),
          ("limits.wordsWrong", "glow", "Pictures in words: people who must say it is wrong before it goes", 3, 1, 50),
          ("limits.handHold", "glow", "Hand signs: how long a sign is held (milliseconds)", 700, 400, 2000), ("limits.poseMinutes", "global", "Pose coach: the camera goes off after (minutes)", 20, 1, 120), ("limits.knowFinds", "global", "Know it: finds a phone remembers", 100, 10, 500), ("limits.nearbyHops", "hush", "Nearby chat: how many phones a message hops over", 3, 1, 6), ("limits.nearbyLinks", "hush", "Nearby chat: phones joined with one phone", 4, 1, 8),
          ("limits.nearbyKb", "hush", "Nearby chat: largest picture (KB, 0 = no pictures)", 300, 0, 2000), ("limits.wallFps", "global", "Live wallpaper: moves per second (0 = stands still)", 12, 0, 30), ("limits.wallMb", "global", "Live wallpaper: largest own video (MB)", 60, 5, 200), ("limits.writeLetters", "global", "Write by hand: longest text (letters)", 300, 50, 2000)]
_E = "defaults.engines."
# What the admin may choose for them, same page: path, section, words, type, usual, options
CHOICES = [(_E + "snapStrength", "global", "Clean shapes: how easily a drawn line becomes a clean shape", "enum", "middle", ["light", "middle", "strong"]), (_E + "doodleStickers", "global", "Clean shapes: a doodle can become a sticker", "bool", True, None),
           (_E + "photoPlaces", "global", "Colours from a photo: where they can be used", "multi", ["app", "chats", "bubbles", "profile", "sites", "ads", "stories"], ["app", "chats", "bubbles", "profile", "sites", "ads", "stories"]),
           (_E + "spinSellers", "global", "Turn it round: which stores may", "enum", "all", ["all", "business"]), (_E + "spinReview", "global", "Turn it round: staff look at the photos first", "bool", True, None),
           (_E + "skyWeather", "global", "Sky: weather and warnings from the sky desk", "bool", True, None), (_E + "skyPlaces", "global", "Sky: where it shows", "multi", ["home", "myday", "travel", "chat"], ["home", "myday", "travel", "chat"]),
           (_E + "mistBadges", "glow", "Map in the mist: badges", "bool", True, None), (_E + "mistPicture", "glow", "Map in the mist: people may share a picture of it (only the size, no street)", "bool", False, None),
           (_E + "starNames", "global", "Star map: names of the stars", "enum", "person", ["person", "own", "world"]), (_E + "starNightly", "global", "Star map: people may ask for a reminder in the evening", "bool", True, None),
           (_E + "spaceKinds", "global", "Make space: what it looks for", "multi", ["same", "blurred", "dark", "screenshots", "videos", "leftovers"], ["same", "blurred", "dark", "screenshots", "videos", "leftovers"]), (_E + "spaceRemind", "global", "Make space: how often it may remind", "enum", "month", ["off", "week", "month"]),
           (_E + "calmSounds", "global", "Calm sounds: which ones", "multi", ["rain", "tin", "sea", "river", "wind", "night", "birds", "bells", "tanpura", "fire", "market", "train"], ["rain", "tin", "sea", "river", "wind", "night", "birds", "bells", "tanpura", "fire", "market", "train"]),
           (_E + "mathsTry", "hush", "Maths: ask the person to try each step first", "bool", True, None), (_E + "swaraLessons", "hush", "Swara tutor: lessons", "multi", ["stairs", "pairs", "sarali2", "sarali3", "threes", "fours"], ["stairs", "pairs", "sarali2", "sarali3", "threes", "fours"]),
           (_E + "swaraShare", "hush", "Swara tutor: a lesson can be sent in a chat", "bool", True, None), (_E + "alertSounds", "global", "Sound alerts: what it listens for", "multi", ["smoke", "baby", "bell", "knock", "cooker", "horn", "loud", "own"], ["smoke", "baby", "bell", "knock", "cooker", "horn", "loud", "own"]),
           (_E + "signalFrom", "global", "Light mode: from which network on", "enum", "3g", ["2g", "3g", "slow"]), (_E + "signalPieces", "global", "Light mode: uploads go in small pieces", "bool", True, None), (_E + "signalVideos", "global", "Light mode: videos wait for a tap", "bool", True, None),
           (_E + "wordsLanguages", "glow", "Pictures in words: languages (none chosen = all)", "multi", [], ["en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur"]),
           (_E + "signsKinds", "glow", "May be edited: which signs count", "multi", ["tool", "made", "mark"], ["tool", "made", "mark"]), (_E + "signsMark", "glow", "May be edited: people may put a hidden mark on their own pictures", "bool", True, None),
           (_E + "signsPlaces", "glow", "May be edited: where the note shows", "multi", ["posts"], ["posts"]), (_E + "signsWords", "glow", "May be edited: your own words for the note (empty = LoopVib's words)", "str", "", None),
           (_E + "handKinds", "glow", "Hand signs: which ones count (hand up, hand down, open palm, thumb up, three fingers)", "multi", ["swipeUp", "swipeDown", "palm", "up", "love"], ["swipeUp", "swipeDown", "palm", "up", "love"]),
           (_E + "poseMoves", "global", "Pose coach: which exercises and poses", "multi", *[["squat", "lunge", "pushup", "arms", "jack", "mountain", "tree", "warrior", "chair", "plank"]] * 2), (_E + "knowKinds", "global", "Know it: what it can name", "multi", *[["things", "birds", "plants", "insects"]] * 2), (_E + "wallKinds", "global", "Live wallpaper: what can be set", "multi", *[["sky", "photo", "film"]] * 2), (_E + "writeLangs", "global", "Write by hand: languages", "multi", *[["ta", "hi", "te", "kn", "ml", "bn", "gu", "en"]] * 2)]
# The modules whose sweep() the clock calls (ideas26_clock.py)
CLOCK = ("fair_draw", "fair_queue", "stock_ahead", "street_issues", "town_mural", "step_down", "if_then", "live_sky", "picture_words", "engine_packs")
