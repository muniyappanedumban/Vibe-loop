// Written by one script from backend/app/social_engines.py (tests/test_social_engines.py checks they are the same): what each engine does until the admin says otherwise.
export const ENGINE_DEFAULTS = {
  "trueFilters": {
    "lookSwipe": true,
    "lookAmt": 100,
    "lookGrain": 100,
    "lookEdges": 100
  },
  "faceLens30": {
    "lensesOn": [
      "marigold",
      "starShades",
      "moonHelmet",
      "paperCrown",
      "lightVisor",
      "cassette",
      "lantern",
      "owl",
      "cloud",
      "fireflies",
      "reef",
      "leaves",
      "frost",
      "mushrooms",
      "peacock",
      "freckles",
      "goldCracks",
      "kolam",
      "galaxy",
      "paint",
      "comic",
      "glass",
      "gum",
      "confetti",
      "thoughts",
      "disco",
      "tinyMe",
      "echo",
      "water",
      "balloon"
    ],
    "lensSize": 100,
    "lensHold": 80
  },
  "twoWayPhoto": {
    "twoShape": "rounded",
    "twoSize": 34,
    "twoEvery": 4
  },
  "cutoutBorder": {
    "cutRim": 5,
    "cutSense": 18
  },
  "photoBooth": {
    "boothShots": 4,
    "boothCount": 3,
    "boothPaper": "White"
  },
  "autoCollage": {
    "collageMost": 8,
    "collageGap": 5,
    "collageRound": 14
  },
  "mirrorLens": {
    "mirrorCount": 6,
    "mirrorZoom": 150,
    "mirrorSpin": 25
  },
  "bounceClip": {
    "bounceMs": 1100,
    "bounceGhost": 4
  }
} as const;
