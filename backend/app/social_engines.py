"""The social engines page (owner 26 Dec 2026, 127 items): the 36 engines, 30 face lenses and 30 photo filters of tab vibeloop10. Pure data, no app imports, so
config_resolver, feature_registry and user_app can all read it. Every switch is OFF. Admin control is what exists already: the Feature Center (on/off, per
person, per place, % of people, holds, history), user-app settings for each engine's own values, the Filter manager and the face lens list for the single
filters and lenses. An engine extends the part named in `needs` and builds no second copy.
(n, key, group, module, kind, needs, name, line). n: the number on the page; 0 = shared by several."""
# the 30 lenses, in the order of the phone's list (mobile/src/lib/lens30.ts)
LENSES = ["marigold", "starShades", "moonHelmet", "paperCrown", "lightVisor", "cassette", "lantern", "owl", "cloud", "fireflies", "reef", "leaves", "frost", "mushrooms", "peacock",
          "freckles", "goldCracks", "kolam", "galaxy", "paint", "comic", "glass", "gum", "confetti", "thoughts", "disco", "tinyMe", "echo", "water", "balloon"]
ENGINES = [
    (8, "trueFilters", "Camera", "glow", "normal", ["filterCatalog", "lookRecipes"], "New filters", "One new filter list for posts, stories, Studio and both cameras. The old filters leave the pickers, and old posts keep a matching look."),
    (0, "artFilters", "Camera", "glow", "normal", ["trueFilters"], "30 photo filters", "Thirty filters that remake a photo on the phone, like mango light, paper fold and pencil, each with its own control."),
    (7, "faceLens30", "Camera", "glow", "normal", ["faceLenses"], "30 face lenses", "Thirty moving lenses that follow your face, live or on a photo you have. They take the place of the 12 drawn tints."),
    (9, "twoWayPhoto", "Camera", "glow", "normal", ["dualCamera"], "Two-way photo", "Front and back photo as one: drag the small one, tap it to swap, and it swaps by itself. The author picks its shape."),
    (10, "cutoutBorder", "Camera", "hush", "normal", ["photoSticker"], "Cut-out sticker border", "Stickers from a photo get a white border, and people choose how closely the photo is cut."),
    (11, "photoBooth", "Camera", "glow", "normal", [], "Photo booth", "Counts down, takes two to four photos and makes a strip with your words on it."),
    (12, "autoCollage", "Camera", "glow", "normal", [], "Collage", "Two to eight photos laid out by themselves. Each tap gives another layout."),
    (13, "mirrorLens", "Camera", "glow", "normal", [], "Mirror lens", "Folds a photo into a turning pattern that people move with a finger."),
    (14, "bounceClip", "Camera", "glow", "normal", ["studioFx", "videoRender"], "Bounce clip", "Short clips that play forward and back, with a trail behind what moves."),
]
# (engine, setting, label, type, default, help, limits). The path is defaults.social.<setting>; the phone reads it through lib/socialEngines.ts.
OPTIONS = [
    ("trueFilters", "lookSwipe", "Filters: swipe on the photo", "bool", True, "A swipe on the photo brings the next filter.", {}),
    ("trueFilters", "lookAmt", "Filters: strongest (%)", "int", 100, "Weakens every colour filter for everybody.", {"min": 20, "max": 100}),
    ("trueFilters", "lookGrain", "Filters: film grain (%)", "int", 100, "0 = no grain in any filter.", {"min": 0, "max": 100}),
    ("trueFilters", "lookEdges", "Filters: dark edges (%)", "int", 100, "0 = no dark edges in any filter.", {"min": 0, "max": 100}),
    ("faceLens30", "lensesOn", "Face lenses: which ones people get", "multi", LENSES, "Tap one to take it away or bring it back.", {"options": LENSES}),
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
]
NEW_KEYS = [e[1] for e in ENGINES]
MODULE = {e[1]: e[3] for e in ENGINES}
META_ROWS = {e[1]: (e[3], "vibeloop10", e[4], e[5]) for e in ENGINES}
LINES = {e[1]: {"name": e[6], "line": e[7]} for e in ENGINES}
SETTINGS = [("defaults.social." + s, MODULE[k], label, kind, default, f"features.{k}: {help}", more) for k, s, label, kind, default, help, more in OPTIONS]
