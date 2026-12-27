"""The social engines page (owner 26 Dec 2026, 127 items): the 36 engines, 30 face lenses and 30 photo filters of tab vibeloop10. Pure data, no app imports, so
config_resolver, feature_registry and user_app can all read it. Every switch is OFF. Admin control is what exists already: the Feature Center (on/off, per
person, per place, % of people, holds, history), user-app settings for each engine's own values, the Filter manager and the face lens list for the single
filters and lenses. An engine extends the part named in `needs` and builds no second copy.
(n, key, group, module, kind, needs, name, line). n: the number on the page; 0 = shared by several."""
# the 30 lenses, in the order of the phone's list (mobile/src/lib/lens30.ts)
LENSES = ["marigold", "starShades", "moonHelmet", "paperCrown", "lightVisor", "cassette", "lantern", "owl", "cloud", "fireflies", "reef", "leaves", "frost", "mushrooms", "peacock",
          "freckles", "goldCracks", "kolam", "galaxy", "paint", "comic", "glass", "gum", "confetti", "thoughts", "disco", "tinyMe", "echo", "water", "balloon"]
# more lenses (mobile/src/lib/lensMore.ts, owner 27 Dec): flat drawings, solid-looking ones, tints. Each list starts empty, so none is offered until the admin picks.
LENSES_FLAT = ["rangoliBand", "paperFlowers", "neonLine", "blockPrint", "monsoonDrops", "sixerBall", "filmSparkle", "hennaVines", "stickerStorm", "chaiSteam", "paperPlanes", "kolamDots"]
LENSES_DEEP = ["chromeHalo", "glassOrbs", "clayCrown", "foilWings", "floatingDiyas", "cubeHat", "pearlStrand", "planetRings", "rainBeads", "kiteDay", "brassGears", "paperBoats"]
LENSES_TINT = ["sunsetWash", "tealCoral", "lightLeak", "neonSplit", "goldHour", "moonlight", "holiDust", "vintageFade", "foilSheen", "emberGlow", "aquaRipple", "roseBlush"]
ENGINES = [
    (8, "trueFilters", "Camera", "glow", "normal", ["filterCatalog", "lookRecipes"], "New filters", "One new filter list for posts, stories, Studio and both cameras. The old filters leave the pickers, and old posts keep a matching look."),
    (0, "artFilters", "Camera", "glow", "normal", ["trueFilters"], "44 photo filters", "Filters that remake a photo on the phone, like night flash, long exposure, red halo and studio skin, each with its own control."),
    (7, "faceLens30", "Camera", "glow", "normal", ["faceLenses"], "30 face lenses", "Thirty moving lenses that follow your face, live or on a photo you have. They take the place of the 12 drawn tints."),
    (9, "twoWayPhoto", "Camera", "glow", "normal", ["dualCamera"], "Two-way photo", "Front and back photo as one: drag the small one, tap it to swap, and it swaps by itself. The author picks its shape."),
    (10, "cutoutBorder", "Camera", "hush", "normal", ["photoSticker"], "Cut-out sticker border", "Stickers from a photo get a white border, and people choose how closely the photo is cut."),
    (11, "photoBooth", "Camera", "glow", "normal", [], "Photo booth", "Counts down, takes two to four photos and makes a strip with your words on it."),
    (12, "autoCollage", "Camera", "glow", "normal", [], "Collage", "Two to eight photos laid out by themselves. Each tap gives another layout."),
    (13, "mirrorLens", "Camera", "glow", "normal", [], "Mirror lens", "Folds a photo into a turning pattern that people move with a finger."),
    (14, "bounceClip", "Camera", "glow", "normal", ["studioFx", "videoRender"], "Bounce clip", "Short clips that play forward and back, with a trail behind what moves."),
    (1, "storyTurns", "Stories", "glow", "normal", [], "Story turns", "Stories turn into each other as a cube, a slide or a fade, and photos move slowly closer."),
    (2, "pollLive", "Stories", "glow", "normal", [], "Live poll bar", "People can put a poll on a story. It is one bar with two answers that keeps moving while friends vote."),
    (3, "hypeSlider", "Stories", "glow", "normal", ["blinkStickers"], "Hype slider", "The slider sticker is dragged with a finger. The mark grows, and then the friends' average shows."),
    (4, "flipCountdown", "Stories", "glow", "normal", ["blinkStickers"], "Flip countdown", "The countdown sticker gets digits that flip, in three colours, with a reminder."),
    (5, "addYoursWall", "Stories", "glow", "normal", ["storyAddYours"], "Add yours wall", "The answers to a story land on a wall of photos, a little crooked."),
    (6, "capsuleGather", "Stories", "glow", "normal", ["capsulePair"], "Capsule for friends", "A memory capsule for up to five friends. It opens when enough of them are there, or after a wait."),
    (15, "clipFeedPlus", "Clips", "glow", "normal", [], "Video feed extras", "Two taps on a video burst into hearts where the finger is, and the next video can come by itself."),
    (16, "beatCuts", "Clips", "glow", "normal", ["videoRender"], "Beat cuts", "Join clips on the drum: punch, whip, flash or split, on every beat, every second or each half."),
    (17, "captionStyles", "Clips", "glow", "normal", [], "Moving captions", "Captions that move with the voice: pop, karaoke, typewriter and bounce."),
    (18, "duetPlus", "Clips", "glow", "normal", ["duets"], "Duet extras", "Both dancers on one stage, a score for how well they move together, and a fix for a late start."),
    (19, "speedCurve", "Clips", "glow", "normal", ["slowMagic"], "Speed curve", "Slow down the best second of a video by dragging a dip on a line, with the rest faster."),
    (20, "liveHearts", "Clips", "glow", "normal", ["live"], "Live hearts", "Hearts that fly over a live show, a count for fast taps, slow mode and hidden spam for the host."),
    (21, "vanishLook", "Chat", "hush", "normal", [], "Vanishing messages", "Messages of a chat of two go a few seconds after they are read: they turn to dust, melt or burn up."),
    (22, "voiceLooks", "Chat", "hush", "normal", ["voiceNotes"], "Voice bubble", "Voice notes show their sound as bars, a wave or dots. Drag to jump, tap to speed up, and the words light up."),
    (24, "fourInRow", "Chat", "hush", "normal", ["chatGames"], "Four in a row", "A new chat game for two, and against the phone in three levels."),
    (25, "drawGlow", "Chat", "hush", "normal", ["sharedBoard"], "Draw together extras", "Neon and rainbow pens, mirrors and lines that fade on the shared board, drawn live with a name."),
    (26, "peekHold", "Chat", "hush", "normal", ["snaps"], "Hold to peek", "A photo that is seen once shows only while a finger holds the screen."),
    (27, "flamePage", "Chat", "hush", "normal", [], "Friend flame", "The Chat Flame as a real flame that grows, with the hours left today and a pass that freezes it."),
    (28, "skyTheme", "Chat", "hush", "normal", [], "Living theme", "A chat background with hills, sea or a city under a sky that follows the time of day."),
    (29, "friendMapAreas", "Friends", "hush", "normal", ["orbit", "friendMap"], "Friend map areas", "Friends who share their place show as an area of a few hundred metres, never the exact spot, unless you allow it here."),
    (30, "friendOrbit", "Friends", "hush", "normal", [], "Friend orbit", "Your friends circle round you: the more you write to each other, the closer they are."),
    (31, "loopCode", "Friends", "hush", "normal", ["friendCode"], "Loop code", "The friend code as a round picture that another phone reads with its camera, also when part of it is covered."),
    (32, "dailyMoment", "Friends", "hush", "normal", [], "Daily moment", "Once a day, at the same surprise minute, friends take one photo each. You see theirs after you post yours."),
    (33, "weekRecap", "Friends", "glow", "normal", [], "Week recap", "Four moving cards about your own week: what you made, your people, your minutes together and your vibe."),
    (34, "avatarMoods", "Friends", "glow", "normal", [], "Avatar with moods", "A drawn you with eight hairstyles that blinks, winks and laughs. It can become the profile photo."),
    (35, "vibeDeck", "Friends", "glow", "normal", [], "Vibe deck", "Adults who joined swipe through people who like the same things. Both have to say hi before anybody is told."),
    (36, "audioRoomPlus", "Friends", "hush", "normal", ["voiceRooms", "groupStage"], "Audio room look", "Voice rooms as a stage: rings while somebody speaks, a raised hand to join, and taking turns."),
]
# (engine, setting, label, type, default, help, limits). The path is defaults.social.<setting>; the phone reads it through lib/socialEngines.ts.
OPTIONS = [
    ("trueFilters", "lookSwipe", "Filters: swipe on the photo", "bool", True, "A swipe on the photo brings the next filter.", {}),
    ("trueFilters", "lookAmt", "Filters: strongest (%)", "int", 100, "Weakens every colour filter for everybody.", {"min": 20, "max": 100}),
    ("trueFilters", "lookGrain", "Filters: film grain (%)", "int", 100, "0 = no grain in any filter.", {"min": 0, "max": 100}),
    ("trueFilters", "lookEdges", "Filters: dark edges (%)", "int", 100, "0 = no dark edges in any filter.", {"min": 0, "max": 100}),
    ("faceLens30", "lensesOn", "Face lenses: which ones people get", "multi", LENSES, "Tap one to take it away or bring it back.", {"options": LENSES}),
    ("faceLens30", "lensesFlat", "Face lenses: flat drawings people get", "multi", [], "Empty = none. Tap one to offer it.", {"options": LENSES_FLAT}),
    ("faceLens30", "lensesDeep", "Face lenses: solid-looking ones people get", "multi", [], "Empty = none. Tap one to offer it.", {"options": LENSES_DEEP}),
    ("faceLens30", "lensesTint", "Face lenses: tints people get", "multi", [], "Empty = none. Colour and light only; no lens lightens skin or changes a face.", {"options": LENSES_TINT}),
    ("faceLens30", "lensSize", "Face lenses: starting size (%)", "int", 100, "People can change it on their photo.", {"min": 70, "max": 140}),
    ("faceLens30", "lensHold", "Face lenses: grip on the face (%)", "int", 80, "100 = follows at once, lower = softer.", {"min": 5, "max": 100}),
    ("twoWayPhoto", "twoShape", "Two-way photo: shape", "enum", "rounded", "The author can choose another.", {"options": ["rounded", "circle", "heart"]}),
    ("twoWayPhoto", "twoSize", "Two-way photo: small picture (%)", "int", 34, "Share of the width.", {"min": 22, "max": 50}),
    ("twoWayPhoto", "twoEvery", "Two-way photo: swaps every (seconds)", "int", 4, "0 = only when somebody taps.", {"min": 0, "max": 10}),
    ("cutoutBorder", "cutRim", "Cut-out sticker: white border", "int", 5, "0 = none. People can change it.", {"min": 0, "max": 10}),
    ("cutoutBorder", "cutSense", "Cut-out sticker: how close it is cut", "int", 18, "Lower keeps more of the photo.", {"min": 4, "max": 60}),
    ("photoBooth", "boothShots", "Photo booth: photos on a strip", "int", 4, "Two to four.", {"min": 2, "max": 4}),
    ("photoBooth", "boothCount", "Photo booth: counts down from", "int", 3, "Before each photo.", {"min": 1, "max": 5}),
    ("photoBooth", "boothPaper", "Photo booth: paper", "enum", "White", "People can choose another.", {"options": ["White", "Black", "Pink", "Lemon"]}),
    ("autoCollage", "collageMost", "Collage: most photos", "int", 8, "Two to eight.", {"min": 2, "max": 8}),
    ("autoCollage", "collageGap", "Collage: gap", "int", 5, "People can change it.", {"min": 0, "max": 14}),
    ("autoCollage", "collageRound", "Collage: round corners", "int", 14, "People can change it.", {"min": 0, "max": 30}),
    ("mirrorLens", "mirrorCount", "Mirror lens: mirrors", "int", 6, "People can change it.", {"min": 2, "max": 14}),
    ("mirrorLens", "mirrorZoom", "Mirror lens: zoom (%)", "int", 150, "People can change it.", {"min": 60, "max": 300}),
    ("mirrorLens", "mirrorSpin", "Mirror lens: turns by itself", "int", 25, "0 = only by hand, below 0 = the other way.", {"min": -100, "max": 100}),
    ("bounceClip", "bounceMs", "Bounce clip: length (thousandths of a second)", "int", 1100, "400 to 3000. People can change it.", {"min": 400, "max": 3000}),
    ("bounceClip", "bounceGhost", "Bounce clip: trail", "int", 4, "0 = none. People can change it.", {"min": 0, "max": 8}),
    ("storyTurns", "turnKind", "Stories: how they turn", "enum", "Cube", "The cube turns only between two people.", {"options": ["Cube", "Slide", "Fade"]}),
    ("storyTurns", "storySec", "Stories: seconds for a photo", "int", 5, "A video keeps its own length.", {"min": 2, "max": 12}),
    ("pollLive", "pollShow", "Live poll: result", "enum", "after", "after = once somebody voted, always = from the start.", {"options": ["after", "always"]}),
    ("pollLive", "pollEvery", "Live poll: new count every (seconds)", "int", 5, "Lower asks the server more often.", {"min": 3, "max": 30}),
    ("hypeSlider", "hypeGrow", "Hype slider: the mark grows by (%)", "int", 90, "0 = it keeps its size.", {"min": 0, "max": 150}),
    ("hypeSlider", "hypeAvg", "Hype slider: show the friends' average", "bool", True, "Shown after the answer only.", {}),
    ("flipCountdown", "flipTint", "Flip countdown: colour", "enum", "Coral", "The author can choose another.", {"options": ["Coral", "Lagoon", "Violet"]}),
    ("addYoursWall", "wallMost", "Add yours wall: photos on it", "int", 12, "The newest. Older ones stay in rows under it.", {"min": 4, "max": 16}),
    ("addYoursWall", "wallMess", "Add yours wall: how crooked", "int", 55, "0 = straight rows.", {"min": 0, "max": 100}),
    ("addYoursWall", "wallPace", "Add yours wall: next photo after (thousandths of a second)", "int", 200, "0 = all at once.", {"min": 0, "max": 4000}),
    ("clipFeedPlus", "clipNext", "Video feed: next video after (seconds)", "int", 0, "0 = people swipe by themselves.", {"min": 0, "max": 12}),
    ("clipFeedPlus", "clipSnap", "Video feed: how quickly a swipe lands", "int", 10, "Low = soft, high = quick.", {"min": 2, "max": 20}),
    ("clipFeedPlus", "clipLove", "Video feed: size of the heart (%)", "int", 140, "50 to 250.", {"min": 50, "max": 250}),
    ("beatCuts", "beatBpm", "Beat cuts: tempo without music", "int", 118, "Beats a minute, when no music is chosen.", {"min": 70, "max": 180}),
    ("beatCuts", "beatEvery", "Beat cuts: cut on", "enum", "beat", "beat = every beat, two = every second one, half = twice a beat.", {"options": ["beat", "two", "half"]}),
    ("beatCuts", "beatStyle", "Beat cuts: first style", "enum", "punch", "People can choose another.", {"options": ["punch", "whip", "flash", "split"]}),
    ("captionStyles", "capStyles", "Moving captions: which ones people get", "multi", ["word", "karaoke", "type", "bounce"], "word = one word at a time.", {"options": ["word", "karaoke", "type", "bounce"]}),
    ("duetPlus", "duetScore", "Duet: show the score", "bool", True, "How well the two move together.", {}),
    ("speedCurve", "curveSlow", "Speed curve: slowest (%)", "int", 25, "People can change it.", {"min": 5, "max": 100}),
    ("speedCurve", "curveFast", "Speed curve: fastest (%)", "int", 150, "People can change it.", {"min": 100, "max": 400}),
    ("speedCurve", "curveWide", "Speed curve: length of the slow part (%)", "int", 16, "People can change it.", {"min": 5, "max": 40}),
    ("liveHearts", "heartsMost", "Live hearts: most in the air", "int", 40, "Fewer is easier on slow phones.", {"min": 5, "max": 60}),
    ("liveHearts", "heartsCombo", "Live hearts: show the count of fast taps", "bool", True, "From three taps on.", {}),
    ("capsuleGather", "gatherNeed", "Capsule for friends: friends needed", "int", 3, "People can change it, from two to five.", {"min": 2, "max": 5}),
    ("vanishLook", "vanishSec", "Vanishing messages: go after (seconds)", "int", 4, "First choice. People can change it, from 2 to 15.", {"min": 2, "max": 15}),
    ("vanishLook", "vanishHow", "Vanishing messages: how they go", "enum", "Dust", "First choice. People can change it.", {"options": ["Dust", "Melt", "Burn"]}),
    ("voiceLooks", "voiceLook", "Voice bubble: look", "enum", "Bars", "How the sound is drawn.", {"options": ["Bars", "Wave", "Dots"]}),
    ("voiceLooks", "voiceTop", "Voice bubble: fastest speed (%)", "int", 200, "A tap goes 1, 1.5, 2 and so on up to this, then half speed.", {"min": 100, "max": 300}),
    ("voiceLooks", "voiceWords", "Voice bubble: the words light up", "bool", True, "When somebody has opened the transcript.", {}),
    ("fourInRow", "fourSkill", "Four in a row: the phone plays", "enum", "Good", "First choice. People can change it.", {"options": ["Easy", "Good", "Strong"]}),
    ("fourInRow", "fourThink", "Four in a row: the phone thinks for (thousandths of a second)", "int", 750, "0 to 3000.", {"min": 0, "max": 3000}),
    ("drawGlow", "drawPen", "Draw together: first pen", "enum", "neon", "People can choose another. plain = a marker.", {"options": ["plain", "neon", "rainbow"]}),
    ("drawGlow", "drawThick", "Draw together: thickness", "int", 6, "People can change it.", {"min": 2, "max": 18}),
    ("drawGlow", "drawMirrors", "Draw together: mirrors", "int", 1, "1 = none. People can change it.", {"min": 1, "max": 10}),
    ("drawGlow", "drawFade", "Draw together: lines fade after (seconds)", "int", 9, "0 = they stay. People can change it.", {"min": 0, "max": 20}),
    ("peekHold", "peekCover", "Hold to peek: hidden by", "enum", "Blur", "A pattern only: nothing of the photo is on the phone before it is held.", {"options": ["Blur", "Tiles", "Frost"]}),
    ("flamePage", "flamePasses", "Friend flame: freeze passes a month", "int", 2, "For each person, over all their chats. 0 = none.", {"min": 0, "max": 10}),
    ("skyTheme", "skyGlass", "Living theme: bubble glass (%)", "int", 60, "Lower lets more of the sky through the other person's bubbles.", {"min": 50, "max": 100}),
    ("friendMapAreas", "mapShow", "Friend map: friends show", "enum", "Area only", "Exact spot lets a person choose it for one share. Nothing hides everybody.", {"options": ["Exact spot", "Area only", "Nothing"]}),
    ("friendMapAreas", "mapArea", "Friend map: size of the area (metres)", "int", 350, "100 to 900. Only the area leaves the phone.", {"min": 100, "max": 900}),
    ("friendMapAreas", "mapJoin", "Friend map: friends who are close show as one", "bool", True, "Marked with the word together.", {}),
    ("friendOrbit", "ringDrift", "Friend orbit: drifts away in a quiet week (%)", "int", 30, "0 = a friend never drifts away.", {"min": 0, "max": 100}),
    ("friendOrbit", "ringSpeed", "Friend orbit: speed (%)", "int", 80, "0 = everybody stands still.", {"min": 0, "max": 200}),
    ("friendOrbit", "ringTrail", "Friend orbit: trails", "bool", True, "A tail behind each friend.", {}),
    ("loopCode", "codeTint", "Loop code: colour", "enum", "Coral", "People can choose another.", {"options": ["Coral", "Ink", "Lagoon"]}),
    ("loopCode", "codeCover", "Loop code: still read when covered (%)", "int", 60, "Lower asks for a cleaner code.", {"min": 0, "max": 60}),
    ("dailyMoment", "momentSec", "Daily moment: time to post (seconds)", "int", 120, "Later is possible and is marked late.", {"min": 10, "max": 180}),
    ("dailyMoment", "momentSee", "Daily moment: see friends", "enum", "After you post", "", {"options": ["After you post", "Any time"]}),
    ("dailyMoment", "momentFrom", "Daily moment: not before (hour, Indian time)", "int", 9, "The minute is a surprise between these two hours.", {"min": 5, "max": 20}),
    ("dailyMoment", "momentTo", "Daily moment: not after (hour, Indian time)", "int", 21, "The minute is a surprise between these two hours.", {"min": 6, "max": 23}),
    ("weekRecap", "recapMs", "Week recap: time for a card (thousandths of a second)", "int", 3500, "2000 to 8000.", {"min": 2000, "max": 8000}),
    ("avatarMoods", "avatarHair", "Avatar with moods: first hair", "enum", "Curls", "People can choose another.", {"options": ["Long", "Waves", "Bob", "Bun", "Curls", "Short", "Fade", "Headscarf"]}),
    ("avatarMoods", "avatarMood", "Avatar with moods: first mood", "enum", "Happy", "People can choose another.", {"options": ["Happy", "Wow", "Wink", "Calm"]}),
    ("vibeDeck", "deckMin", "Vibe deck: lowest match shown (%)", "int", 60, "How many interests two people share.", {"min": 0, "max": 95}),
    ("vibeDeck", "deckFlick", "Vibe deck: flick needed", "int", 70, "How far a card is pushed before it goes.", {"min": 30, "max": 120}),
    ("vibeDeck", "deckDaily", "Vibe deck: cards a day", "int", 50, "For each person.", {"min": 5, "max": 200}),
    ("audioRoomPlus", "roomStage", "Audio room: people on the stage", "int", 4, "With the host.", {"min": 2, "max": 6}),
    ("audioRoomPlus", "roomVoice", "Audio room: voice trigger (%)", "int", 35, "How loud somebody has to be before the rings light up.", {"min": 5, "max": 80}),
    ("audioRoomPlus", "roomTurns", "Audio room: speakers", "enum", "Everyone at once", "Take turns = one open microphone at a time.", {"options": ["Everyone at once", "Take turns"]}),
]
NEW_KEYS = [e[1] for e in ENGINES]
MODULE = {e[1]: e[3] for e in ENGINES}
META_ROWS = {e[1]: (e[3], "vibeloop10", e[4], e[5]) for e in ENGINES}
LINES = {e[1]: {"name": e[6], "line": e[7]} for e in ENGINES}
# How an engine runs, by its name: in power saver what is drawn again and again is drawn about ten times a second and nothing moves for ever; frozen, nothing moves by itself.
# An engine in neither list runs at full speed. The phone's lib/engineRun.ts asks both, with the wish for less motion and a low battery.
RUNS = [("enginesSave", "Social engines: in power saver", "Less is drawn, for phones that get warm. Admin, Social engines."), ("enginesStill", "Social engines: frozen", "Nothing moves by itself; everything still works. Admin, Social engines.")]
SETTINGS = [("defaults.social." + s, MODULE[k], label, kind, default, f"features.{k}: {help}", more) for k, s, label, kind, default, help, more in OPTIONS]
CALM = ("cutoutBorder", "bounceClip", "beatCuts", "duetPlus", "voiceLooks", "dailyMoment")      # nothing in these moves by itself on the phone, so there is nothing to slow down
MOVING = [k for k in NEW_KEYS if k not in CALM]
try: from .engines27 import NEW_KEYS as _LIVE
except ImportError: from engines27 import NEW_KEYS as _LIVE      # read alone, by a script
MAY_RUN = MOVING + _LIVE      # the live photos (engines27.py) stand on the same admin page and run the same three ways
ADULTS = ("friendMapAreas", "vibeDeck")      # adults only whatever the admin sets: routes_orbit._minor and engine_friends ask it on the server
SETTINGS += [("defaults.social." + s, "global", label, "multi", [], help, {"options": MAY_RUN}) for s, label, help in RUNS]
