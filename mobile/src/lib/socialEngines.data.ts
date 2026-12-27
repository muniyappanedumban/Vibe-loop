// Written by one script from backend/app/social_engines.py (tests/test_social_engines.py checks they are the same): what each engine does until the admin says otherwise.
export const ENGINE_DEFAULTS = {
  "trueFilters": {
    "lookSwipe": true,
    "lookAmt": 100,
    "lookGrain": 100,
    "lookEdges": 100
  },
  "faceLens30": {
    "lensesFlat": [],
    "lensesDeep": [],
    "lensesTint": [],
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
  },
  "storyTurns": {
    "turnKind": "Cube",
    "storySec": 5
  },
  "pollLive": {
    "pollShow": "after",
    "pollEvery": 5
  },
  "hypeSlider": {
    "hypeGrow": 90,
    "hypeAvg": true
  },
  "flipCountdown": {
    "flipTint": "Coral"
  },
  "addYoursWall": {
    "wallMost": 12,
    "wallMess": 55,
    "wallPace": 200
  },
  "clipFeedPlus": {
    "clipNext": 0,
    "clipSnap": 10,
    "clipLove": 140
  },
  "beatCuts": {
    "beatBpm": 118,
    "beatEvery": "beat",
    "beatStyle": "punch"
  },
  "captionStyles": {
    "capStyles": [
      "word",
      "karaoke",
      "type",
      "bounce"
    ]
  },
  "duetPlus": {
    "duetScore": true
  },
  "speedCurve": {
    "curveSlow": 25,
    "curveFast": 150,
    "curveWide": 16
  },
  "liveHearts": {
    "heartsMost": 40,
    "heartsCombo": true
  },
  "capsuleGather": {
    "gatherNeed": 3
  },
  "vanishLook": {
    "vanishSec": 4,
    "vanishHow": "Dust"
  },
  "voiceLooks": {
    "voiceLook": "Bars",
    "voiceTop": 200,
    "voiceWords": true
  },
  "fourInRow": {
    "fourSkill": "Good",
    "fourThink": 750
  },
  "drawGlow": {
    "drawPen": "neon",
    "drawThick": 6,
    "drawMirrors": 1,
    "drawFade": 9
  },
  "peekHold": {
    "peekCover": "Blur"
  },
  "flamePage": {
    "flamePasses": 2
  },
  "skyTheme": {
    "skyGlass": 60
  },
  "friendMapAreas": {
    "mapShow": "Area only",
    "mapArea": 350,
    "mapJoin": true
  },
  "friendOrbit": {
    "ringDrift": 30,
    "ringSpeed": 80,
    "ringTrail": true
  },
  "loopCode": {
    "codeTint": "Coral",
    "codeCover": 60
  },
  "dailyMoment": {
    "momentSec": 120,
    "momentSee": "After you post",
    "momentFrom": 9,
    "momentTo": 21
  },
  "weekRecap": {
    "recapMs": 3500
  },
  "avatarMoods": {
    "avatarHair": "Curls",
    "avatarMood": "Happy"
  },
  "vibeDeck": {
    "deckMin": 60,
    "deckFlick": 70,
    "deckDaily": 50
  },
  "audioRoomPlus": {
    "roomStage": 4,
    "roomVoice": 35,
    "roomTurns": "Everyone at once"
  }
} as const;
/** Every engine, in the order of the list. */
export const ENGINE_KEYS = ["trueFilters", "artFilters", "faceLens30", "twoWayPhoto", "cutoutBorder", "photoBooth", "autoCollage", "mirrorLens", "bounceClip", "storyTurns", "pollLive", "hypeSlider", "flipCountdown", "addYoursWall", "capsuleGather", "clipFeedPlus", "beatCuts", "captionStyles", "duetPlus", "speedCurve", "liveHearts", "vanishLook", "voiceLooks", "fourInRow", "drawGlow", "peekHold", "flamePage", "skyTheme", "friendMapAreas", "friendOrbit", "loopCode", "dailyMoment", "weekRecap", "avatarMoods", "vibeDeck", "audioRoomPlus"] as const;
export type EngineName = (typeof ENGINE_KEYS)[number];
