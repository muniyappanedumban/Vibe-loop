// Written by one script from backend/app/engines27.py (tests/test_engines27.py checks they are the same): the live photos, as one group of the engines page.
import type { EngineRow } from './engineList';
export const LIVE_GROUPS: [string, EngineRow[]][] = [
  ["Live photos", [
    {"k": "rackFocus", "n": 0, "needs": [], "own": ["rackBlur"]},
    {"k": "stepInside", "n": 0, "needs": [], "own": ["insideDepth"]},
    {"k": "lightMixer", "n": 0, "needs": [], "own": ["mixerWarm"]},
    {"k": "cinemagraph", "n": 0, "needs": [], "own": ["cineSpeed"]},
    {"k": "studioLight", "n": 0, "needs": [], "own": ["studioRim"]},
    {"k": "hologram", "n": 0, "needs": [], "own": ["holoBeam"]},
    {"k": "portalWindow", "n": 0, "needs": [], "own": ["portalTo", "portalSize"]},
    {"k": "materialMe", "n": 0, "needs": [], "own": ["materSpin"]},
    {"k": "timeSlice", "n": 0, "needs": [], "own": ["sliceCount"]},
    {"k": "titleBehind", "n": 0, "needs": [], "own": ["behindStyle"]},
    {"k": "multiMe", "n": 0, "needs": [], "own": ["multiMost"]},
    {"k": "longExposure", "n": 0, "needs": [], "own": ["expoSecs", "expoLight"]},
    {"k": "innerWorld", "n": 0, "needs": [], "own": ["innerPlace"]},
    {"k": "colourWheels", "n": 0, "needs": [], "own": ["wheelsContrast", "wheelsColour"]},
    {"k": "filmPoster", "n": 0, "needs": [], "own": []},
    {"k": "dollyZoom", "n": 0, "needs": [], "own": []},
    {"k": "struckMedal", "n": 0, "needs": [], "own": ["medalMetal"]},
    {"k": "holoPass", "n": 0, "needs": [], "own": []},
    {"k": "chromeName", "n": 0, "needs": [], "own": ["chromeFinish"]},
    {"k": "signGlass", "n": 0, "needs": [], "own": ["signInk", "signReplay"]},
    {"k": "photoTrailer", "n": 0, "needs": [], "own": ["trailerBeat"]},
    {"k": "photoTable", "n": 0, "needs": [], "own": ["tableSlide"]},
    {"k": "photoCuts", "n": 0, "needs": [], "own": ["cutsSpeed", "cutsChange"]},
    {"k": "wallPaint", "n": 0, "needs": [], "own": ["wallRoller"]},
    {"k": "sceneWords", "n": 0, "needs": [], "own": []}]]];
