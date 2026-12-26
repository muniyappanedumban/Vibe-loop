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
    "def": 60,
    "min": 30,
    "max": 90,
    "by": 1
   },
   {
    "s": "nightFilm",
    "c": "f",
    "t": "int",
    "def": 150,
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
    "def": 40,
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
 }
} as const;
export const CLIP = {"s": "liveClipSecs", "def": 5, "min": 2, "max": 10} as const;
