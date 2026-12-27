// Written by one script from backend/app/social_engines.py (tests/test_social_engines.py checks they are the same): the engines of the social engines page, by group. n: the number on the owner's page.
export type EngineRow = { k: string; n: number; needs: string[]; /** its own values, defaults.social.… */ own: string[]; /** nothing in it moves by itself */ calm?: boolean; /** adults only, the server keeps it so */ adults?: boolean };
export const ENGINE_GROUPS: [string, EngineRow[]][] = [
  ["Camera", [
    {"k": "trueFilters", "n": 8, "needs": ["filterCatalog", "lookRecipes"], "own": ["lookSwipe", "lookAmt", "lookGrain", "lookEdges"]},
    {"k": "artFilters", "n": 0, "needs": ["trueFilters"], "own": []},
    {"k": "faceLens30", "n": 7, "needs": ["faceLenses"], "own": ["lensesOn", "lensesFlat", "lensesDeep", "lensesTint", "lensSize", "lensHold"]},
    {"k": "twoWayPhoto", "n": 9, "needs": ["dualCamera"], "own": ["twoShape", "twoSize", "twoEvery"]},
    {"k": "cutoutBorder", "n": 10, "needs": ["photoSticker"], "own": ["cutRim", "cutSense"], "calm": true},
    {"k": "photoBooth", "n": 11, "needs": [], "own": ["boothShots", "boothCount", "boothPaper"]},
    {"k": "autoCollage", "n": 12, "needs": [], "own": ["collageMost", "collageGap", "collageRound"]},
    {"k": "mirrorLens", "n": 13, "needs": [], "own": ["mirrorCount", "mirrorZoom", "mirrorSpin"]},
    {"k": "bounceClip", "n": 14, "needs": ["studioFx", "videoRender"], "own": ["bounceMs", "bounceGhost"], "calm": true}]],
  ["Stories", [
    {"k": "storyTurns", "n": 1, "needs": [], "own": ["turnKind", "storySec"]},
    {"k": "pollLive", "n": 2, "needs": [], "own": ["pollShow", "pollEvery"]},
    {"k": "hypeSlider", "n": 3, "needs": ["blinkStickers"], "own": ["hypeGrow", "hypeAvg"]},
    {"k": "flipCountdown", "n": 4, "needs": ["blinkStickers"], "own": ["flipTint"]},
    {"k": "addYoursWall", "n": 5, "needs": ["storyAddYours"], "own": ["wallMost", "wallMess", "wallPace"]},
    {"k": "capsuleGather", "n": 6, "needs": ["capsulePair"], "own": ["gatherNeed"]}]],
  ["Clips", [
    {"k": "clipFeedPlus", "n": 15, "needs": [], "own": ["clipNext", "clipSnap", "clipLove"]},
    {"k": "beatCuts", "n": 16, "needs": ["videoRender"], "own": ["beatBpm", "beatEvery", "beatStyle"], "calm": true},
    {"k": "captionStyles", "n": 17, "needs": [], "own": ["capStyles"]},
    {"k": "duetPlus", "n": 18, "needs": ["duets"], "own": ["duetScore"], "calm": true},
    {"k": "speedCurve", "n": 19, "needs": ["slowMagic"], "own": ["curveSlow", "curveFast", "curveWide"]},
    {"k": "liveHearts", "n": 20, "needs": ["live"], "own": ["heartsMost", "heartsCombo"]}]],
  ["Chat", [
    {"k": "vanishLook", "n": 21, "needs": [], "own": ["vanishSec", "vanishHow"]},
    {"k": "voiceLooks", "n": 22, "needs": ["voiceNotes"], "own": ["voiceLook", "voiceTop", "voiceWords"], "calm": true},
    {"k": "fourInRow", "n": 24, "needs": ["chatGames"], "own": ["fourSkill", "fourThink"]},
    {"k": "drawGlow", "n": 25, "needs": ["sharedBoard"], "own": ["drawPen", "drawThick", "drawMirrors", "drawFade"]},
    {"k": "peekHold", "n": 26, "needs": ["snaps"], "own": ["peekCover"]},
    {"k": "flamePage", "n": 27, "needs": [], "own": ["flamePasses"]},
    {"k": "skyTheme", "n": 28, "needs": [], "own": ["skyGlass"]}]],
  ["Friends", [
    {"k": "friendMapAreas", "n": 29, "needs": ["orbit", "friendMap"], "own": ["mapShow", "mapArea", "mapJoin"], "adults": true},
    {"k": "friendOrbit", "n": 30, "needs": [], "own": ["ringDrift", "ringSpeed", "ringTrail"]},
    {"k": "loopCode", "n": 31, "needs": ["friendCode"], "own": ["codeTint", "codeCover"]},
    {"k": "dailyMoment", "n": 32, "needs": [], "own": ["momentSec", "momentSee", "momentFrom", "momentTo"], "calm": true},
    {"k": "weekRecap", "n": 33, "needs": [], "own": ["recapMs"]},
    {"k": "avatarMoods", "n": 34, "needs": [], "own": ["avatarHair", "avatarMood"]},
    {"k": "vibeDeck", "n": 35, "needs": [], "own": ["deckMin", "deckFlick", "deckDaily"], "adults": true},
    {"k": "audioRoomPlus", "n": 36, "needs": ["voiceRooms", "groupStage"], "own": ["roomStage", "roomVoice", "roomTurns"]}]]];
