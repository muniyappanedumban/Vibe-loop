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
 }
} as const;
export const CLIP = {"s": "liveClipSecs", "def": 5, "min": 2, "max": 10} as const;
