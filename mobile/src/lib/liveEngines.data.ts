// Written by backend/scripts/live_lists.py from backend/app/engines27.py (tests/test_engines27.py checks they are the same): the live engines and what each does until the admin says otherwise.
export const LIVE = {
 "rackFocus": {
  "id": "rack",
  "own": [
   {
    "s": "rackBlur",
    "c": "b",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 160,
    "by": 100
   }
  ]
 },
 "stepInside": {
  "id": "inside",
  "own": [
   {
    "s": "insideDepth",
    "c": "d",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 160,
    "by": 100
   }
  ]
 },
 "lightMixer": {
  "id": "mixer",
  "own": [
   {
    "s": "mixerWarm",
    "c": "w",
    "t": "int",
    "def": 0,
    "min": -100,
    "max": 100,
    "by": 100
   }
  ]
 },
 "cinemagraph": {
  "id": "cine",
  "own": [
   {
    "s": "cineSpeed",
    "c": "sp",
    "t": "int",
    "def": 38,
    "min": 10,
    "max": 100,
    "by": 100
   }
  ]
 },
 "studioLight": {
  "id": "studio",
  "own": [
   {
    "s": "studioRim",
    "c": "rim",
    "t": "int",
    "def": 80,
    "min": 0,
    "max": 150,
    "by": 100
   }
  ]
 },
 "hologram": {
  "id": "holo",
  "own": [
   {
    "s": "holoBeam",
    "c": "c",
    "t": "enum",
    "def": "Ice",
    "options": [
     "Ice",
     "Violet",
     "Mint",
     "Amber"
    ]
   }
  ]
 },
 "portalWindow": {
  "id": "portal",
  "own": [
   {
    "s": "portalTo",
    "c": "to",
    "t": "enum",
    "def": "Lake",
    "options": [
     "Lake",
     "Loft",
     "Street"
    ]
   },
   {
    "s": "portalSize",
    "c": "r",
    "t": "int",
    "def": 92,
    "min": 50,
    "max": 130,
    "by": 1
   }
  ]
 },
 "materialMe": {
  "id": "mater",
  "own": [
   {
    "s": "materSpin",
    "c": "sp",
    "t": "int",
    "def": 50,
    "min": 0,
    "max": 150,
    "by": 100
   }
  ]
 },
 "timeSlice": {
  "id": "slice",
  "own": [
   {
    "s": "sliceCount",
    "c": "n",
    "t": "int",
    "def": 8,
    "min": 3,
    "max": 14,
    "by": 1
   }
  ]
 },
 "titleBehind": {
  "id": "behind",
  "own": [
   {
    "s": "behindStyle",
    "c": "st",
    "t": "enum",
    "def": "Solid",
    "options": [
     "Solid",
     "Outline",
     "Sunset"
    ]
   }
  ]
 },
 "multiMe": {
  "id": "multi",
  "own": [
   {
    "s": "multiMost",
    "c": "mx",
    "t": "int",
    "def": 6,
    "min": 2,
    "max": 7,
    "by": 1
   }
  ]
 },
 "longExposure": {
  "id": "expo",
  "own": [
   {
    "s": "expoSecs",
    "c": "t",
    "t": "int",
    "def": 9,
    "min": 4,
    "max": 20,
    "by": 1
   },
   {
    "s": "expoLight",
    "c": "c",
    "t": "enum",
    "def": "Warm",
    "options": [
     "Warm",
     "Ice",
     "Rainbow"
    ]
   }
  ]
 },
 "innerWorld": {
  "id": "inner",
  "own": [
   {
    "s": "innerPlace",
    "c": "w",
    "t": "enum",
    "def": "Lake",
    "options": [
     "Lake",
     "Street",
     "Loft"
    ]
   }
  ]
 },
 "colourWheels": {
  "id": "wheels",
  "own": [
   {
    "s": "wheelsContrast",
    "c": "ct",
    "t": "int",
    "def": 108,
    "min": 70,
    "max": 150,
    "by": 100
   },
   {
    "s": "wheelsColour",
    "c": "st",
    "t": "int",
    "def": 108,
    "min": 0,
    "max": 180,
    "by": 100
   }
  ]
 },
 "filmPoster": {
  "id": "poster",
  "own": []
 },
 "dollyZoom": {
  "id": "dolly",
  "own": []
 },
 "struckMedal": {
  "id": "medal",
  "own": [
   {
    "s": "medalMetal",
    "c": "m",
    "t": "enum",
    "def": "Gold",
    "options": [
     "Gold",
     "Silver",
     "Copper"
    ]
   }
  ]
 },
 "holoPass": {
  "id": "pass",
  "own": []
 },
 "chromeName": {
  "id": "chrome",
  "own": [
   {
    "s": "chromeFinish",
    "c": "m",
    "t": "enum",
    "def": "Chrome",
    "options": [
     "Chrome",
     "Gold",
     "Pearl",
     "Night blue"
    ]
   }
  ]
 },
 "signGlass": {
  "id": "sign",
  "own": [
   {
    "s": "signInk",
    "c": "i",
    "t": "enum",
    "def": "Gold",
    "options": [
     "Gold",
     "Neon",
     "White"
    ]
   },
   {
    "s": "signReplay",
    "c": "rp",
    "t": "bool",
    "def": true
   }
  ]
 },
 "photoTrailer": {
  "id": "trailer",
  "own": [
   {
    "s": "trailerBeat",
    "c": "b",
    "t": "int",
    "def": 118,
    "min": 90,
    "max": 150,
    "by": 1
   }
  ]
 },
 "photoTable": {
  "id": "photos",
  "own": [
   {
    "s": "tableSlide",
    "c": "fr",
    "t": "int",
    "def": 150,
    "min": 50,
    "max": 300,
    "by": 100
   }
  ]
 },
 "photoCuts": {
  "id": "cut",
  "own": [
   {
    "s": "cutsSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   },
   {
    "s": "cutsChange",
    "c": "au",
    "t": "bool",
    "def": true
   }
  ]
 },
 "wallPaint": {
  "id": "paint",
  "own": [
   {
    "s": "wallRoller",
    "c": "r",
    "t": "int",
    "def": 30,
    "min": 14,
    "max": 46,
    "by": 1
   }
  ]
 },
 "sceneWords": {
  "id": "write",
  "own": []
 },
 "weekAura": {
  "id": "aura",
  "own": []
 },
 "livingTicket": {
  "id": "ticket",
  "own": [
   {
    "s": "ticketLook",
    "c": "look",
    "t": "enum",
    "def": "Dawn",
    "options": [
     "Dawn",
     "Sunset",
     "City"
    ]
   }
  ]
 },
 "voiceSculpture": {
  "id": "sculpt",
  "own": [
   {
    "s": "sculptTurn",
    "c": "sp",
    "t": "int",
    "def": 60,
    "min": 0,
    "max": 200,
    "by": 100
   }
  ]
 },
 "photoTunnel": {
  "id": "tunnel",
  "own": [
   {
    "s": "tunnelDrift",
    "c": "sp",
    "t": "int",
    "def": 35,
    "min": 0,
    "max": 100,
    "by": 100
   }
  ]
 },
 "doorClock": {
  "id": "race",
  "own": [
   {
    "s": "doorClockCount",
    "c": "c",
    "t": "enum",
    "def": "Time gone",
    "options": [
     "Time gone",
     "Time left"
    ]
   }
  ]
 },
 "partyBox": {
  "id": "party",
  "own": [
   {
    "s": "partyNight",
    "c": "m",
    "t": "enum",
    "def": "Film night",
    "options": [
     "Film night",
     "Birthday",
     "Match day"
    ]
   },
   {
    "s": "partyPeople",
    "c": "n",
    "t": "int",
    "def": 8,
    "min": 2,
    "max": 30,
    "by": 1
   },
   {
    "s": "partyDrinks",
    "c": "dr",
    "t": "int",
    "def": 15,
    "min": 5,
    "max": 30,
    "by": 10
   },
   {
    "s": "partySnacks",
    "c": "sn",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   }
  ]
 },
 "shopAisle": {
  "id": "aisle",
  "own": [
   {
    "s": "aisleDrift",
    "c": "sp",
    "t": "int",
    "def": 50,
    "min": 0,
    "max": 150,
    "by": 100
   },
   {
    "s": "aisleNeon",
    "c": "c",
    "t": "enum",
    "def": "Pink",
    "options": [
     "Pink",
     "Blue",
     "Lime"
    ]
   }
  ]
 },
 "groupStreet": {
  "id": "deal",
  "own": [
   {
    "s": "streetSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 300,
    "by": 100
   }
  ]
 },
 "fridgeLight": {
  "id": "fridge",
  "own": [
   {
    "s": "fridgeSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   },
   {
    "s": "fridgeMissing",
    "c": "mx",
    "t": "int",
    "def": 2,
    "min": 0,
    "max": 5,
    "by": 1
   }
  ]
 },
 "cartBeat": {
  "id": "beat",
  "own": [
   {
    "s": "cartBeatSpeed",
    "c": "b",
    "t": "int",
    "def": 104,
    "min": 80,
    "max": 140,
    "by": 1
   }
  ]
 },
 "productDuel": {
  "id": "duel",
  "own": [
   {
    "s": "duelSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   }
  ]
 },
 "unboxMoment": {
  "id": "unbox",
  "own": [
   {
    "s": "unboxInside",
    "c": "g",
    "t": "enum",
    "def": "Headphones",
    "options": [
     "Headphones",
     "Camera",
     "Helmet",
     "Flowers"
    ]
   }
  ]
 },
 "dishApart": {
  "id": "apart",
  "own": [
   {
    "s": "apartGap",
    "c": "g",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 140,
    "by": 100
   },
   {
    "s": "apartTurn",
    "c": "sp",
    "t": "int",
    "def": 40,
    "min": 0,
    "max": 100,
    "by": 100
   }
  ]
 },
 "craveMap": {
  "id": "crave",
  "own": [
   {
    "s": "cravePull",
    "c": "p",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 160,
    "by": 100
   },
   {
    "s": "craveVeg",
    "c": "veg",
    "t": "bool",
    "def": false
   }
  ]
 },
 "surpriseDish": {
  "id": "cloche",
  "own": [
   {
    "s": "surpriseVeg",
    "c": "veg",
    "t": "bool",
    "def": false
   },
   {
    "s": "surpriseSteam",
    "c": "st",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 150,
    "by": 100
   }
  ]
 },
 "warmClock": {
  "id": "heat",
  "own": [
   {
    "s": "warmMinutes",
    "c": "s",
    "t": "int",
    "def": 60,
    "min": 30,
    "max": 120,
    "by": 1
   }
  ]
 },
 "kitchenCity": {
  "id": "kitchens",
  "own": [
   {
    "s": "citySpeed",
    "c": "sp",
    "t": "int",
    "def": 70,
    "min": 0,
    "max": 200,
    "by": 100
   },
   {
    "s": "cityGlow",
    "c": "sh",
    "t": "enum",
    "def": "Near",
    "options": [
     "Near",
     "Fast"
    ]
   }
  ]
 },
 "dishTable": {
  "id": "susan",
  "own": [
   {
    "s": "tableTurns",
    "c": "fr",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   }
  ]
 },
 "flameDial": {
  "id": "flame",
  "own": [
   {
    "s": "flameDish",
    "c": "d",
    "t": "enum",
    "def": "Ramen",
    "options": [
     "Ramen",
     "Biryani",
     "Momo"
    ]
   },
   {
    "s": "flameHeight",
    "c": "h",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 150,
    "by": 100
   }
  ]
 },
 "pauseShop": {
  "id": "pause",
  "own": [
   {
    "s": "pauseHold",
    "c": "h",
    "t": "int",
    "def": 9,
    "min": 4,
    "max": 20,
    "by": 10
   }
  ]
 },
 "hourMenu": {
  "id": "hours",
  "own": [
   {
    "s": "hourRain",
    "c": "rain",
    "t": "bool",
    "def": false
   },
   {
    "s": "hourRoom",
    "c": "zm",
    "t": "int",
    "def": 125,
    "min": 100,
    "max": 160,
    "by": 100
   }
  ]
 }
} as const;
export const CLIP = {"s": "liveClipSecs", "def": 5, "min": 2, "max": 10} as const;
