"""Live engines: the shop and the food. The same shapes as in engines27.py; drawn by assets/live/g_shop.js."""
# (key, id on the page, module, kind, needs, name, line)
ENGINES = [
    ("doorClock", "race", "glow", "normal", ["shop"], "Door clock", "An order on its way as a clock: each step lights up when the shop or the driver really marks it."),
    ("partyBox", "party", "glow", "normal", [], "Party in a box", "Say how many people and what kind of night, and about the right amount of everything flies out of a box."),
    ("shopAisle", "aisle", "glow", "normal", ["shop"], "Endless aisle", "Walk through a neon street of real products from the shop. A tap puts one into the cart."),
    ("groupStreet", "deal", "glow", "normal", ["shop", "groupBuy"], "Street deal", "A group buy as a small street: one window lights up for each person who joined."),
    ("fridgeLight", "fridge", "glow", "normal", ["myDayRecipes"], "Fridge light", "Tick what is at home, slide a light over the fridge and see which checked recipes fit it now."),
    ("cartBeat", "beat", "glow", "normal", ["shop"], "Cart beat", "Each thing in the cart is an instrument, and together they play a small tune."),
    ("productDuel", "duel", "glow", "normal", ["shop"], "Two in the ring", "Two products side by side, one round for each fact their shops give: price, stars, distance."),
    ("unboxMoment", "unbox", "glow", "normal", [], "Unbox", "Cut the tape with a finger and the present rises in light, with a photo of your own if you like."),
    ("dishApart", "apart", "glow", "normal", ["myDayRecipes"], "Take it apart", "A checked recipe pulled apart in the air. Leave parts out and put the rest on the shopping list."),
    ("craveMap", "crave", "glow", "normal", [], "Craving map", "Put a finger between soft and crunchy, calm and fire, and a dish comes to you."),
    ("surpriseDish", "cloche", "glow", "normal", ["shop"], "Lift the lid", "Lift a silver lid and find a dish that a kitchen near you sells."),
    ("warmClock", "heat", "glow", "normal", ["shop"], "Since the kitchen", "How many minutes ago the food of an order was packed, shown as a glow that fades."),
    ("kitchenCity", "kitchens", "glow", "normal", ["shop", "shopNear"], "Kitchen city", "Fly over the town at night. Each glowing tower is a kitchen near you that is open now."),
    ("dishTable", "susan", "hush", "normal", ["chatUpi", "splitBill"], "Group table", "The shared bill of a group chat on a round table: choose who shares which dish, and each part counts itself."),
    ("flameDial", "flame", "glow", "normal", [], "Flame dial", "Turn a flame to choose the spice of a dish. Your own photo can feel the heat too."),
    ("pauseShop", "pause", "glow", "normal", ["shoppingTags"], "Pause and look", "The products tagged on a video, one at a time. Holding the button opens one."),
    ("hourMenu", "hours", "glow", "normal", [], "Hour menu", "Turn a clock, and the room, the light and the dish change with the hour."),
]
_YOU = "People can change it."
# (engine, setting, control on the page, label, type, default, help, limits, steps in one)
OPTIONS = [
    ("doorClock", "doorClockCount", "c", "Door clock: what the big number counts", "enum", "Time gone", "Time left is shown only while the shop gave a time. " + _YOU, {"options": ["Time gone", "Time left"]}, 0),
    ("partyBox", "partyNight", "m", "Party in a box: the night it starts with", "enum", "Film night", _YOU, {"options": ["Film night", "Birthday", "Match day"]}, 0),
    ("partyBox", "partyPeople", "n", "Party in a box: people it starts with", "int", 8, _YOU, {"min": 2, "max": 30}, 1),
    ("partyBox", "partyDrinks", "dr", "Party in a box: drinks for ten people", "int", 15, _YOU, {"min": 5, "max": 30}, 10),
    ("partyBox", "partySnacks", "sn", "Party in a box: snacks (%)", "int", 100, _YOU, {"min": 50, "max": 200}, 100),
    ("shopAisle", "aisleDrift", "sp", "Endless aisle: walking by itself (%)", "int", 50, _YOU, {"min": 0, "max": 150}, 100),
    ("shopAisle", "aisleNeon", "c", "Endless aisle: colour of the neon", "enum", "Pink", _YOU, {"options": ["Pink", "Blue", "Lime"]}, 0),
    ("groupStreet", "streetSpeed", "sp", "Street deal: how fast the windows light (%)", "int", 100, _YOU, {"min": 30, "max": 300}, 100),
    ("fridgeLight", "fridgeSpeed", "sp", "Fridge light: speed of the light (%)", "int", 100, _YOU, {"min": 40, "max": 200}, 100),
    ("fridgeLight", "fridgeMissing", "mx", "Fridge light: most things a recipe may miss", "int", 2, _YOU, {"min": 0, "max": 5}, 1),
    ("cartBeat", "cartBeatSpeed", "b", "Cart beat: beats a minute", "int", 104, _YOU, {"min": 80, "max": 140}, 1),
    ("productDuel", "duelSpeed", "sp", "Two in the ring: speed (%)", "int", 100, _YOU, {"min": 50, "max": 200}, 100),
    ("unboxMoment", "unboxInside", "g", "Unbox: what is inside without a photo", "enum", "Headphones", _YOU, {"options": ["Headphones", "Camera", "Helmet", "Flowers"]}, 0),
    ("dishApart", "apartGap", "g", "Take it apart: gap between the parts (%)", "int", 100, _YOU, {"min": 50, "max": 140}, 100),
    ("dishApart", "apartTurn", "sp", "Take it apart: slow turn (%)", "int", 40, _YOU, {"min": 0, "max": 100}, 100),
    ("craveMap", "cravePull", "p", "Craving map: pull of the finger (%)", "int", 100, _YOU, {"min": 40, "max": 160}, 100),
    ("craveMap", "craveVeg", "veg", "Craving map: vegetarian only at the start", "bool", False, _YOU, {}, 0),
    ("surpriseDish", "surpriseVeg", "veg", "Lift the lid: vegetarian only at the start", "bool", False, _YOU, {}, 0),
    ("surpriseDish", "surpriseSteam", "st", "Lift the lid: steam (%)", "int", 100, _YOU, {"min": 30, "max": 150}, 100),
    ("warmClock", "warmMinutes", "s", "Since the kitchen: minutes on the picture", "int", 60, _YOU, {"min": 30, "max": 120}, 1),
    ("kitchenCity", "citySpeed", "sp", "Kitchen city: flight speed (%)", "int", 70, _YOU, {"min": 0, "max": 200}, 100),
    ("kitchenCity", "cityGlow", "sh", "Kitchen city: what glows brighter", "enum", "Near", "Near = closer to the person; Fast = the store's usual minutes. " + _YOU, {"options": ["Near", "Fast"]}, 0),
    ("dishTable", "tableTurns", "fr", "Group table: how long it spins (%)", "int", 100, _YOU, {"min": 40, "max": 200}, 100),
    ("flameDial", "flameDish", "d", "Flame dial: the dish", "enum", "Ramen", _YOU, {"options": ["Ramen", "Biryani", "Momo"]}, 0),
    ("flameDial", "flameHeight", "h", "Flame dial: height of the fire (%)", "int", 100, _YOU, {"min": 50, "max": 150}, 100),
    ("pauseShop", "pauseHold", "h", "Pause and look: how long to hold (tenths of a second)", "int", 9, _YOU, {"min": 4, "max": 20}, 10),
    ("hourMenu", "hourRain", "rain", "Hour menu: rain outside", "bool", False, _YOU, {}, 0),
    ("hourMenu", "hourRoom", "zm", "Hour menu: how close the room is (%)", "int", 125, _YOU, {"min": 100, "max": 160}, 100),
]
IN_PLACE = ("groupStreet", "dishTable")      # they open inside another part of the app: no page of their own, no way in for RAJI
WORDS = {
    "doorClock": ("door clock", "order clock"), "partyBox": ("party in a box", "party box"), "shopAisle": ("endless aisle", "shop aisle"), "fridgeLight": ("fridge light", "what can i cook"), "cartBeat": ("cart beat",),
    "productDuel": ("product duel", "two in the ring"), "unboxMoment": ("unbox",), "dishApart": ("dish apart", "take a dish apart"), "craveMap": ("craving map",), "surpriseDish": ("surprise dish", "lift the lid"),
    "warmClock": ("warm clock", "since the kitchen"), "kitchenCity": ("kitchen city",), "flameDial": ("flame dial",), "pauseShop": ("pause and look",), "hourMenu": ("hour menu",),
}
