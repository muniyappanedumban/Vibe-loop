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
    "def": 110,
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
 }
} as const;
export const CLIP = {"s": "liveClipSecs", "def": 5, "min": 2, "max": 10} as const;
