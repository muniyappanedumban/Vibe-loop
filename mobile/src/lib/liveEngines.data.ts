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
   },
   {
    "s": "stepInsideHourDay",
    "c": "hr",
    "t": "int",
    "def": 183,
    "min": 0,
    "max": 239,
    "by": 10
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
  "own": [
   {
    "s": "posterFirst",
    "c": "ly",
    "t": "int",
    "def": 1,
    "min": 1,
    "max": 6,
    "by": 1
   }
  ]
 },
 "dollyZoom": {
  "id": "dolly",
  "own": [
   {
    "s": "dollyPull",
    "c": "pl",
    "t": "int",
    "def": 190,
    "min": 80,
    "max": 260,
    "by": 100
   }
  ]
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
  "own": [
   {
    "s": "cardShine",
    "c": "fo",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 160,
    "by": 100
   }
  ]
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
   },
   {
    "s": "photoTablePhotos",
    "c": "n",
    "t": "int",
    "def": 9,
    "min": 5,
    "max": 12,
    "by": 1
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
   },
   {
    "s": "wallLight",
    "c": "l",
    "t": "enum",
    "def": "Day",
    "options": [
     "Day",
     "Evening",
     "TV on"
    ]
   }
  ]
 },
 "sceneWords": {
  "id": "write",
  "own": [
   {
    "s": "scenePerson",
    "c": "fr",
    "t": "int",
    "def": 100,
    "min": 70,
    "max": 130,
    "by": 100
   },
   {
    "s": "sceneRain",
    "c": "wr",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 140,
    "by": 100
   }
  ]
 },
 "weekAura": {
  "id": "aura",
  "own": [
   {
    "s": "auraSparks",
    "c": "sk",
    "t": "int",
    "def": 26,
    "min": 0,
    "max": 60,
    "by": 1
   }
  ]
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
 "crowdLights": {
  "id": "stadium",
  "own": [
   {
    "s": "crowdColour",
    "c": "c",
    "t": "enum",
    "def": "White",
    "options": [
     "White",
     "Pink",
     "Blue",
     "Gold"
    ]
   },
   {
    "s": "crowdTwinkle",
    "c": "tw",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 200,
    "by": 100
   }
  ]
 },
 "groupSkyline": {
  "id": "skyline",
  "own": [
   {
    "s": "skylineHour",
    "c": "hr",
    "t": "int",
    "def": 21,
    "min": 17,
    "max": 24,
    "by": 1
   },
   {
    "s": "skylineTurn",
    "c": "sp",
    "t": "int",
    "def": 60,
    "min": 0,
    "max": 200,
    "by": 100
   },
   {
    "s": "skylineDays",
    "c": "d",
    "t": "enum",
    "def": "30 days",
    "options": [
     "7 days",
     "30 days",
     "90 days"
    ]
   }
  ]
 },
 "liveDial": {
  "id": "radio",
  "own": [
   {
    "s": "dialStatic",
    "c": "st",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 140,
    "by": 100
   },
   {
    "s": "dialMost",
    "c": "n",
    "t": "int",
    "def": 8,
    "min": 2,
    "max": 8,
    "by": 1
   }
  ]
 },
 "liquidVote": {
  "id": "liquid",
  "own": [
   {
    "s": "liquidDrops",
    "c": "r",
    "t": "int",
    "def": 5,
    "min": 1,
    "max": 12,
    "by": 1
   },
   {
    "s": "liquidWaves",
    "c": "w",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 200,
    "by": 100
   }
  ]
 },
 "crowdCharge": {
  "id": "power",
  "own": [
   {
    "s": "chargeGoal",
    "c": "g",
    "t": "int",
    "def": 200,
    "min": 20,
    "max": 2000,
    "by": 1
   },
   {
    "s": "chargeBurst",
    "c": "b",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 160,
    "by": 100
   }
  ]
 },
 "roomRadar": {
  "id": "radar",
  "own": [
   {
    "s": "radarMost",
    "c": "n",
    "t": "int",
    "def": 6,
    "min": 2,
    "max": 6,
    "by": 1
   },
   {
    "s": "radarWaves",
    "c": "l",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 160,
    "by": 100
   }
  ]
 },
 "blindPick": {
  "id": "blind",
  "own": [
   {
    "s": "curtainMost",
    "c": "n",
    "t": "int",
    "def": 3,
    "min": 2,
    "max": 3,
    "by": 1
   },
   {
    "s": "curtainSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 200,
    "by": 100
   }
  ]
 },
 "groupMosaic": {
  "id": "mosaic",
  "own": [
   {
    "s": "mosaicMatch",
    "c": "m",
    "t": "int",
    "def": 72,
    "min": 30,
    "max": 100,
    "by": 100
   },
   {
    "s": "mosaicAcross",
    "c": "g",
    "t": "int",
    "def": 30,
    "min": 18,
    "max": 36,
    "by": 1
   }
  ]
 },
 "trendStorm": {
  "id": "storm",
  "own": [
   {
    "s": "stormWind",
    "c": "w",
    "t": "int",
    "def": 100,
    "min": 20,
    "max": 200,
    "by": 100
   },
   {
    "s": "stormMost",
    "c": "n",
    "t": "int",
    "def": 6,
    "min": 3,
    "max": 7,
    "by": 1
   }
  ]
 },
 "mindFloor": {
  "id": "minds",
  "own": [
   {
    "s": "floorMost",
    "c": "n",
    "t": "int",
    "def": 150,
    "min": 20,
    "max": 220,
    "by": 1
   },
   {
    "s": "floorSecs",
    "c": "s",
    "t": "int",
    "def": 5,
    "min": 3,
    "max": 12,
    "by": 1
   }
  ]
 },
 "contextLens": {
  "id": "lens",
  "own": [
   {
    "s": "lensRound",
    "c": "r",
    "t": "int",
    "def": 66,
    "min": 44,
    "max": 90,
    "by": 1
   }
  ]
 },
 "replyGalaxy": {
  "id": "galaxy",
  "own": [
   {
    "s": "galaxyMost",
    "c": "n",
    "t": "int",
    "def": 90,
    "min": 20,
    "max": 160,
    "by": 1
   },
   {
    "s": "galaxyTilt",
    "c": "t",
    "t": "int",
    "def": 42,
    "min": 20,
    "max": 100,
    "by": 100
   }
  ]
 },
 "captionClash": {
  "id": "clash",
  "own": [
   {
    "s": "clashLights",
    "c": "c",
    "t": "int",
    "def": 6,
    "min": 1,
    "max": 20,
    "by": 1
   }
  ]
 },
 "thirdUmpire": {
  "id": "umpire",
  "own": [
   {
    "s": "umpireSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 160,
    "by": 100
   },
   {
    "s": "umpireScore",
    "c": "sc",
    "t": "bool",
    "def": true
   }
  ]
 },
 "nextBall": {
  "id": "nextball",
  "own": [
   {
    "s": "nextBallSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   },
   {
    "s": "nextBallStyle",
    "c": "pr",
    "t": "enum",
    "def": "Normal",
    "options": [
     "Careful",
     "Normal",
     "Wild"
    ]
   }
  ]
 },
 "dayInSixty": {
  "id": "digest",
  "own": [
   {
    "s": "sixtyBeat",
    "c": "b",
    "t": "int",
    "def": 112,
    "min": 80,
    "max": 150,
    "by": 1
   },
   {
    "s": "sixtyMood",
    "c": "m",
    "t": "enum",
    "def": "Bold",
    "options": [
     "Bold",
     "Calm",
     "Neon"
    ]
   }
  ]
 },
 "hotSeat": {
  "id": "hotseat",
  "own": [
   {
    "s": "seatSecs",
    "c": "s",
    "t": "int",
    "def": 60,
    "min": 20,
    "max": 120,
    "by": 1
   },
   {
    "s": "seatMost",
    "c": "q",
    "t": "int",
    "def": 5,
    "min": 3,
    "max": 6,
    "by": 1
   }
  ]
 },
 "ghostRun": {
  "id": "ghost",
  "own": [
   {
    "s": "ghostSpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 160,
    "by": 100
   }
  ]
 },
 "shadowPose": {
  "id": "pose",
  "own": [
   {
    "s": "poseSpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 160,
    "by": 100
   },
   {
    "s": "poseLight",
    "c": "c",
    "t": "enum",
    "def": "Amber",
    "options": [
     "Amber",
     "Violet",
     "Ice"
    ]
   }
  ]
 },
 "voiceFlyer": {
  "id": "flyer",
  "own": [
   {
    "s": "flyerSpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 160,
    "by": 100
   },
   {
    "s": "flyerOver",
    "c": "v",
    "t": "enum",
    "def": "Coast",
    "options": [
     "Coast",
     "Peaks",
     "Night town"
    ]
   }
  ]
 },
 "secretDoor": {
  "id": "door",
  "own": [
   {
    "s": "doorMetal",
    "c": "m",
    "t": "enum",
    "def": "Bronze",
    "options": [
     "Bronze",
     "Steel",
     "Rose"
    ]
   }
  ]
 },
 "lightHockey": {
  "id": "hockey",
  "own": [
   {
    "s": "hockeySpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 70,
    "max": 160,
    "by": 100
   }
  ]
 },
 "towerOfUs": {
  "id": "tower",
  "own": [
   {
    "s": "towerSwing",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 180,
    "by": 100
   }
  ]
 },
 "laserLine": {
  "id": "laser",
  "own": [
   {
    "s": "laserLight",
    "c": "c",
    "t": "enum",
    "def": "Red",
    "options": [
     "Red",
     "Green",
     "Blue"
    ]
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
   },
   {
    "s": "partyWeight",
    "c": "w",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 160,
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
 },
 "fitFilm": {
  "id": "fit",
  "own": [
   {
    "s": "fitShine",
    "c": "f",
    "t": "enum",
    "def": "Ikat",
    "options": [
     "Silk",
     "Denim",
     "Brocade",
     "Sequins",
     "Ikat",
     "Velvet"
    ]
   },
   {
    "s": "fitLine",
    "c": "n",
    "t": "int",
    "def": 0,
    "min": -20,
    "max": 20,
    "by": 1
   },
   {
    "s": "fitSize",
    "c": "z",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   }
  ]
 },
 "clothTouch": {
  "id": "cloth",
  "own": [
   {
    "s": "clothShine",
    "c": "f",
    "t": "enum",
    "def": "Silk",
    "options": [
     "Silk",
     "Denim",
     "Brocade",
     "Sequins",
     "Ikat",
     "Velvet"
    ]
   },
   {
    "s": "clothSize",
    "c": "z",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   }
  ]
 },
 "jewelLight": {
  "id": "jewel",
  "own": [
   {
    "s": "jewelTurn",
    "c": "sp",
    "t": "int",
    "def": 25,
    "min": 0,
    "max": 150,
    "by": 100
   }
  ]
 },
 "livingWindow": {
  "id": "window9",
  "own": [
   {
    "s": "windowSign",
    "c": "c",
    "t": "enum",
    "def": "Pink",
    "options": [
     "Pink",
     "Amber",
     "Ice"
    ]
   }
  ]
 },
 "playableAd": {
  "id": "playad",
  "own": [
   {
    "s": "playadRub",
    "c": "n",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 150,
    "by": 100
   }
  ]
 },
 "dropCurtain": {
  "id": "curtain",
  "own": [
   {
    "s": "curtainColour",
    "c": "c",
    "t": "enum",
    "def": "Red",
    "options": [
     "Red",
     "Blue",
     "Green"
    ]
   }
  ]
 },
 "chatCinema": {
  "id": "cinema",
  "own": [
   {
    "s": "cinemaPace",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 180,
    "by": 100
   },
   {
    "s": "cinemaBars",
    "c": "bars",
    "t": "bool",
    "def": true
   },
   {
    "s": "cinemaRain",
    "c": "rain",
    "t": "bool",
    "def": true
   }
  ]
 },
 "roundTable": {
  "id": "round",
  "own": [
   {
    "s": "roundFollow",
    "c": "auto",
    "t": "bool",
    "def": true
   },
   {
    "s": "roundLamp",
    "c": "lamp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 150,
    "by": 100
   }
  ]
 },
 "nightOut": {
  "id": "night",
  "own": [
   {
    "s": "nightDinner",
    "c": "d",
    "t": "int",
    "def": 50,
    "min": 30,
    "max": 90,
    "by": 1
   },
   {
    "s": "nightFilm",
    "c": "f",
    "t": "int",
    "def": 140,
    "min": 90,
    "max": 180,
    "by": 1
   },
   {
    "s": "nightRideHome",
    "c": "r",
    "t": "int",
    "def": 30,
    "min": 10,
    "max": 90,
    "by": 1
   }
  ]
 },
 "typedAlive": {
  "id": "alive",
  "own": [
   {
    "s": "alivePace",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   }
  ]
 },
 "bubbleStuff": {
  "id": "bubs",
  "own": [
   {
    "s": "stuffWobble",
    "c": "sq",
    "t": "int",
    "def": 35,
    "min": 0,
    "max": 100,
    "by": 100
   },
   {
    "s": "stuffByWords",
    "c": "auto",
    "t": "bool",
    "def": true
   }
  ]
 },
 "touchSync": {
  "id": "touch",
  "own": [
   {
    "s": "touchSecs",
    "c": "s",
    "t": "int",
    "def": 36,
    "min": 20,
    "max": 80,
    "by": 10
   }
  ]
 },
 "litWindows": {
  "id": "windows",
  "own": [
   {
    "s": "windowsRain",
    "c": "rain",
    "t": "bool",
    "def": true
   }
  ]
 },
 "tripGlobe": {
  "id": "globe",
  "own": [
   {
    "s": "globeSway",
    "c": "sp",
    "t": "int",
    "def": 50,
    "min": 0,
    "max": 150,
    "by": 100
   },
   {
    "s": "globeClose",
    "c": "near",
    "t": "bool",
    "def": true
   }
  ]
 },
 "dreamPlace": {
  "id": "dream",
  "own": [
   {
    "s": "dreamHour",
    "c": "hr",
    "t": "int",
    "def": 174,
    "min": 50,
    "max": 210,
    "by": 10
   }
  ]
 },
 "goldenSeat": {
  "id": "golden",
  "own": [
   {
    "s": "goldenClouds",
    "c": "sp",
    "t": "int",
    "def": 50,
    "min": 0,
    "max": 150,
    "by": 100
   }
  ]
 },
 "balconyView": {
  "id": "view",
  "own": [
   {
    "s": "balconySide",
    "c": "v",
    "t": "enum",
    "def": "Sea",
    "options": [
     "Sea",
     "Hills",
     "City"
    ]
   },
   {
    "s": "balconyFloor",
    "c": "fl",
    "t": "int",
    "def": 12,
    "min": 2,
    "max": 30,
    "by": 1
   }
  ]
 },
 "dronePreview": {
  "id": "drone",
  "own": [
   {
    "s": "droneSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 200,
    "by": 100
   },
   {
    "s": "droneLand",
    "c": "pl",
    "t": "enum",
    "def": "Valley",
    "options": [
     "Valley",
     "Coast",
     "City"
    ]
   }
  ]
 },
 "routeFilm": {
  "id": "film2",
  "own": [
   {
    "s": "filmStartHour",
    "c": "hr",
    "t": "int",
    "def": 65,
    "min": 50,
    "max": 180,
    "by": 10
   },
   {
    "s": "filmDaySecs",
    "c": "sec",
    "t": "int",
    "def": 36,
    "min": 20,
    "max": 80,
    "by": 10
   }
  ]
 },
 "nightRide": {
  "id": "ride",
  "own": [
   {
    "s": "rideMood",
    "c": "v",
    "t": "enum",
    "def": "Neon",
    "options": [
     "Neon",
     "Gold",
     "Rain"
    ]
   },
   {
    "s": "rideLights",
    "c": "ln",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 150,
    "by": 100
   }
  ]
 },
 "findEachOther": {
  "id": "find",
  "own": [
   {
    "s": "findShine",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   },
   {
    "s": "findSound",
    "c": "snd",
    "t": "bool",
    "def": true
   }
  ]
 },
 "fitsRide": {
  "id": "fits",
  "own": [
   {
    "s": "fitsRoll",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 200,
    "by": 100
   },
   {
    "s": "fitsSound",
    "c": "snd",
    "t": "bool",
    "def": true
   }
  ]
 },
 "beatRain": {
  "id": "rain",
  "own": [
   {
    "s": "rainMinutes",
    "c": "m",
    "t": "int",
    "def": 20,
    "min": 5,
    "max": 90,
    "by": 1
   },
   {
    "s": "rainNow",
    "c": "r",
    "t": "enum",
    "def": "Light rain",
    "options": [
     "Dry",
     "Light rain",
     "Heavy rain",
     "Water on the road"
    ]
   },
   {
    "s": "rainLeave",
    "c": "w",
    "t": "int",
    "def": 0,
    "min": 0,
    "max": 180,
    "by": 1
   }
  ]
 },
 "brightWay": {
  "id": "bright",
  "own": [
   {
    "s": "brightGlow",
    "c": "g",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 150,
    "by": 100
   },
   {
    "s": "brightWalk",
    "c": "walk",
    "t": "bool",
    "def": true
   }
  ]
 },
 "riderHud": {
  "id": "hud",
  "own": [
   {
    "s": "hudColour",
    "c": "c",
    "t": "enum",
    "def": "Ice",
    "options": [
     "Ice",
     "Amber",
     "Green"
    ]
   },
   {
    "s": "hudRoad",
    "c": "sp",
    "t": "int",
    "def": 80,
    "min": 0,
    "max": 160,
    "by": 100
   }
  ]
 },
 "wayTogether": {
  "id": "same",
  "own": [
   {
    "s": "togetherPace",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 20,
    "max": 200,
    "by": 100
   },
   {
    "s": "togetherAll",
    "c": "all",
    "t": "bool",
    "def": true
   }
  ]
 },
 "fareWave": {
  "id": "wave",
  "own": [
   {
    "s": "waveRide",
    "c": "v",
    "t": "enum",
    "def": "Auto",
    "options": [
     "Auto",
     "Bike",
     "Car"
    ]
   },
   {
    "s": "waveHigh",
    "c": "sw",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 160,
    "by": 100
   }
  ]
 },
 "rajiOrb": {
  "id": "orb",
  "own": [
   {
    "s": "orbColour",
    "c": "c",
    "t": "enum",
    "def": "Blue",
    "options": [
     "Blue",
     "Rose",
     "Mint"
    ]
   }
  ]
 },
 "holdYes": {
  "id": "yes",
  "own": [
   {
    "s": "yesHoldTenths",
    "c": "h",
    "t": "int",
    "def": 12,
    "min": 6,
    "max": 24,
    "by": 10
   }
  ]
 },
 "circleAsk": {
  "id": "ask",
  "own": [
   {
    "s": "circlePen",
    "c": "p",
    "t": "enum",
    "def": "Blue",
    "options": [
     "Blue",
     "Lime",
     "Pink"
    ]
   }
  ]
 },
 "wayRace": {
  "id": "agents",
  "own": [
   {
    "s": "raceSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   }
  ]
 },
 "nightCurve": {
  "id": "draw",
  "own": [
   {
    "s": "nightThings",
    "c": "n",
    "t": "int",
    "def": 5,
    "min": 3,
    "max": 6,
    "by": 1
   }
  ]
 },
 "washFloor": {
  "id": "wash",
  "own": [
   {
    "s": "washJet",
    "c": "r",
    "t": "int",
    "def": 27,
    "min": 14,
    "max": 44,
    "by": 1
   },
   {
    "s": "washDone",
    "c": "f",
    "t": "int",
    "def": 93,
    "min": 80,
    "max": 99,
    "by": 1
   }
  ]
 },
 "pointRoom": {
  "id": "point",
  "own": [
   {
    "s": "pointFault",
    "c": "fx",
    "t": "bool",
    "def": true
   }
  ]
 },
 "stickyMarks": {
  "id": "notes",
  "own": [
   {
    "s": "marksShake",
    "c": "sh",
    "t": "int",
    "def": 80,
    "min": 0,
    "max": 160,
    "by": 100
   },
   {
    "s": "marksInk",
    "c": "c",
    "t": "enum",
    "def": "Lime",
    "options": [
     "Lime",
     "Pink",
     "White"
    ]
   }
  ]
 },
 "doorEye": {
  "id": "knock",
  "own": [
   {
    "s": "doorKnock",
    "c": "kn",
    "t": "bool",
    "def": true
   }
  ]
 },
 "lampMood": {
  "id": "mood",
  "own": [
   {
    "s": "lampFirst",
    "c": "m",
    "t": "enum",
    "def": "Film night",
    "options": [
     "Film night",
     "Party",
     "Morning",
     "Calm",
     "Rainy"
    ]
   },
   {
    "s": "lampBright",
    "c": "d",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 150,
    "by": 100
   }
  ]
 },
 "hallSeat": {
  "id": "seat",
  "own": [
   {
    "s": "seatFriends",
    "c": "n",
    "t": "int",
    "def": 3,
    "min": 1,
    "max": 6,
    "by": 1
   },
   {
    "s": "seatFilm",
    "c": "p",
    "t": "enum",
    "def": "Lake",
    "options": [
     "Lake",
     "Neon street"
    ]
   }
  ]
 },
 "filmChoices": {
  "id": "direct",
  "own": [
   {
    "s": "filmDrift",
    "c": "dr",
    "t": "int",
    "def": 50,
    "min": 0,
    "max": 100,
    "by": 100
   },
   {
    "s": "filmBars",
    "c": "br",
    "t": "bool",
    "def": true
   }
  ]
 },
 "scoreScene": {
  "id": "score",
  "own": [
   {
    "s": "scoreBeat",
    "c": "b",
    "t": "int",
    "def": 84,
    "min": 60,
    "max": 130,
    "by": 1
   }
  ]
 },
 "cameraRail": {
  "id": "rail",
  "own": [
   {
    "s": "railTenths",
    "c": "s",
    "t": "int",
    "def": 46,
    "min": 20,
    "max": 90,
    "by": 10
   }
  ]
 },
 "foleyPads": {
  "id": "foley",
  "own": [
   {
    "s": "foleySpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 160,
    "by": 100
   },
   {
    "s": "foleyHelp",
    "c": "help",
    "t": "bool",
    "def": true
   }
  ]
 },
 "stageLights": {
  "id": "cue",
  "own": [
   {
    "s": "crowdBeat",
    "c": "b",
    "t": "int",
    "def": 120,
    "min": 60,
    "max": 150,
    "by": 1
   }
  ]
 },
 "frontRow": {
  "id": "front",
  "own": [
   {
    "s": "rowBeat",
    "c": "b",
    "t": "int",
    "def": 112,
    "min": 80,
    "max": 140,
    "by": 1
   }
  ]
 },
 "endlessDive": {
  "id": "dive",
  "own": [
   {
    "s": "diveSpeed",
    "c": "s",
    "t": "int",
    "def": 80,
    "min": 30,
    "max": 200,
    "by": 100
   }
  ]
 },
 "peakRibbon": {
  "id": "peaks",
  "own": [
   {
    "s": "peakBest",
    "c": "k",
    "t": "int",
    "def": 38,
    "min": 10,
    "max": 90,
    "by": 100
   }
  ]
 },
 "photoWall": {
  "id": "wall",
  "own": [
   {
    "s": "wallCurve",
    "c": "r",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 140,
    "by": 100
   },
   {
    "s": "wallTurn",
    "c": "mir",
    "t": "bool",
    "def": true
   }
  ]
 },
 "crowdChoir": {
  "id": "choir",
  "own": [
   {
    "s": "choirMood",
    "c": "m",
    "t": "enum",
    "def": "Warm",
    "options": [
     "Warm",
     "Dark",
     "Bright"
    ]
   },
   {
    "s": "choirMost",
    "c": "n",
    "t": "int",
    "def": 16,
    "min": 4,
    "max": 24,
    "by": 1
   }
  ]
 },
 "danceTrail": {
  "id": "trail",
  "own": [
   {
    "s": "trailLight",
    "c": "c",
    "t": "enum",
    "def": "Fire",
    "options": [
     "Fire",
     "Ocean",
     "Neon"
    ]
   },
   {
    "s": "trailSpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 160,
    "by": 100
   }
  ]
 },
 "beatRelay": {
  "id": "relay",
  "own": [
   {
    "s": "relaySpeed",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 70,
    "max": 140,
    "by": 1
   }
  ]
 },
 "scratchDeck": {
  "id": "deck",
  "own": [
   {
    "s": "deckColour",
    "c": "v",
    "t": "enum",
    "def": "Black",
    "options": [
     "Black",
     "Amber",
     "Violet"
    ]
   }
  ]
 },
 "bassRoom": {
  "id": "bass",
  "own": [
   {
    "s": "bassLight",
    "c": "c",
    "t": "enum",
    "def": "Orange",
    "options": [
     "Orange",
     "Blue",
     "Pink"
    ]
   },
   {
    "s": "bassSpeed",
    "c": "s",
    "t": "int",
    "def": 96,
    "min": 60,
    "max": 140,
    "by": 1
   }
  ]
 },
 "duetLine": {
  "id": "duet",
  "own": [
   {
    "s": "duetHard",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 160,
    "by": 100
   }
  ]
 },
 "festivalScene": {
  "id": "fest",
  "own": [
   {
    "s": "festivalDrawSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 200,
    "by": 100
   },
   {
    "s": "festivalNameOn",
    "c": "nm",
    "t": "bool",
    "def": true
   }
  ]
 },
 "lanternSky": {
  "id": "lantern",
  "own": [
   {
    "s": "lanternDrift",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 30,
    "max": 200,
    "by": 100
   }
  ]
 },
 "colourStorm": {
  "id": "storm9",
  "own": [
   {
    "s": "stormCloud",
    "c": "sz",
    "t": "int",
    "def": 100,
    "min": 60,
    "max": 150,
    "by": 100
   }
  ]
 },
 "kiteDuel": {
  "id": "kite",
  "own": [
   {
    "s": "kiteColour",
    "c": "c",
    "t": "enum",
    "def": "Red",
    "options": [
     "Red",
     "Green",
     "Violet"
    ]
   }
  ]
 },
 "candleBlow": {
  "id": "candles",
  "own": [
   {
    "s": "candleBreath",
    "c": "s",
    "t": "int",
    "def": 100,
    "min": 40,
    "max": 200,
    "by": 100
   }
  ]
 },
 "petStar": {
  "id": "petstar",
  "own": [
   {
    "s": "petKind",
    "c": "kd",
    "t": "enum",
    "def": "Dog",
    "options": [
     "Dog",
     "Cat",
     "Bird",
     "Rabbit",
     "Other pet"
    ]
   },
   {
    "s": "petFilm",
    "c": "fl",
    "t": "enum",
    "def": "The Last Biscuit",
    "options": [
     "The Last Biscuit",
     "Star of the North",
     "Sofa, Interrupted",
     "Night Watch"
    ]
   }
  ]
 },
 "storyLamp": {
  "id": "lamp9",
  "own": [
   {
    "s": "lampStory",
    "c": "st",
    "t": "enum",
    "def": "The tiger and the boat",
    "options": [
     "The tiger and the boat",
     "The moon thief"
    ]
   }
  ]
 },
 "familyFrame": {
  "id": "frame9",
  "own": [
   {
    "s": "frameFades",
    "c": "f",
    "t": "bool",
    "def": true
   }
  ]
 },
 "callWindow": {
  "id": "window1",
  "own": [
   {
    "s": "windowFog",
    "c": "f",
    "t": "int",
    "def": 100,
    "min": 0,
    "max": 300,
    "by": 100
   }
  ]
 },
 "callStage": {
  "id": "callset",
  "own": [
   {
    "s": "stageFilm",
    "c": "g",
    "t": "enum",
    "def": "Night train",
    "options": [
     "Night train",
     "First light",
     "Old studio"
    ]
   },
   {
    "s": "stageSecs",
    "c": "s",
    "t": "int",
    "def": 6,
    "min": 3,
    "max": 20,
    "by": 1
   }
  ]
 },
 "streetStage": {
  "id": "streetst",
  "own": [
   {
    "s": "streetFade",
    "c": "f",
    "t": "int",
    "def": 100,
    "min": 20,
    "max": 200,
    "by": 100
   }
  ]
 },
 "walkHome": {
  "id": "walk",
  "own": [
   {
    "s": "walkFriends",
    "c": "k",
    "t": "int",
    "def": 4,
    "min": 2,
    "max": 5,
    "by": 1
   },
   {
    "s": "walkAskSecs",
    "c": "a",
    "t": "int",
    "def": 15,
    "min": 10,
    "max": 60,
    "by": 1
   },
   {
    "s": "walkLostSecs",
    "c": "l",
    "t": "int",
    "def": 90,
    "min": 60,
    "max": 300,
    "by": 1
   },
   {
    "s": "walkRestSecs",
    "c": "r",
    "t": "int",
    "def": 120,
    "min": 30,
    "max": 600,
    "by": 1
   }
  ]
 },
 "fanRiver": {
  "id": "river9",
  "own": [
   {
    "s": "fanLights",
    "c": "n",
    "t": "int",
    "def": 420,
    "min": 150,
    "max": 600,
    "by": 1
   }
  ]
 },
 "skillReel": {
  "id": "skill",
  "own": [
   {
    "s": "reelSecs",
    "c": "s",
    "t": "int",
    "def": 3,
    "min": 2,
    "max": 6,
    "by": 1
   }
  ]
 },
 "roomKey": {
  "id": "roomkey",
  "own": [
   {
    "s": "keyHour",
    "c": "hr",
    "t": "int",
    "def": 186,
    "min": 60,
    "max": 235,
    "by": 10
   }
  ]
 },
 "avatarMove": {
  "id": "move",
  "own": [
   {
    "s": "movePlace",
    "c": "bg",
    "t": "enum",
    "def": "Studio",
    "options": [
     "Studio",
     "Sunset",
     "Night",
     "Garden",
     "Party",
     "Lamps",
     "Flowers",
     "Lanterns",
     "Snow"
    ]
   },
   {
    "s": "moveNear",
    "c": "nr",
    "t": "enum",
    "def": "Whole",
    "options": [
     "Whole",
     "Half",
     "Face"
    ]
   },
   {
    "s": "moveCamera",
    "c": "cm",
    "t": "enum",
    "def": "Slow",
    "options": [
     "Slow",
     "Still",
     "Round"
    ]
   },
   {
    "s": "moveLight",
    "c": "li",
    "t": "enum",
    "def": "Day",
    "options": [
     "Day",
     "Studio",
     "Evening"
    ]
   },
   {
    "s": "moveSpeed",
    "c": "sp",
    "t": "int",
    "def": 100,
    "min": 50,
    "max": 160,
    "by": 100
   },
   {
    "s": "moveBeat",
    "c": "bt",
    "t": "int",
    "def": 112,
    "min": 60,
    "max": 180,
    "by": 1
   },
   {
    "s": "moveEach",
    "c": "ea",
    "t": "int",
    "def": 4,
    "min": 2,
    "max": 10,
    "by": 1
   },
   {
    "s": "moveHair",
    "c": "sw",
    "t": "bool",
    "def": true
   }
  ]
 }
} as const;
export const CLIP = {"s": "liveClipSecs", "def": 5, "min": 2, "max": 10} as const;
