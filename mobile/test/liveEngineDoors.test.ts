// Each live engine of LoopVib15's list has one closed door in the app: a page that asks for its switch (and for what the switch stands on), or a place in a chat, call, post or shop that asks for it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import { join } from 'node:path';
import * as D from '../src/lib/defaultFeatures.ts'; import { LIVE } from '../src/lib/liveEngines.data.ts';

const KEYS = ['liquidVote', 'litWindows', 'liveDial', 'livingTicket', 'livingWindow', 'longExposure', 'materialMe', 'mindFloor', 'multiMe', 'nextBall', 'nightCurve', 'nightRide', 'partyBox', 'pauseShop', 'peakRibbon', 'petStar', 'photoCuts',
  'photoTable', 'photoTrailer', 'photoTunnel', 'pointRoom', 'productDuel', 'rajiOrb', 'replyGalaxy', 'riderHud', 'roomKey', 'roomRadar', 'roundTable', 'routeFilm', 'sceneWords', 'scoreScene', 'scratchDeck', 'shadowPose', 'shopAisle',
  'skillReel', 'stageLights', 'stepInside', 'stickyMarks', 'storyLamp', 'struckMedal', 'studioLight', 'surpriseDish', 'thirdUmpire', 'timeSlice', 'towerOfUs', 'trendStorm', 'tripGlobe', 'typedAlive', 'unboxMoment', 'voiceSculpture',
  'wallPaint', 'washFloor', 'wayRace', 'weekAura',
  'balconyView', 'bassRoom', 'beatRain', 'blindPick', 'brightWay', 'bubbleStuff', 'callStage', 'cameraRail', 'captionClash', 'cartBeat', 'chatCinema', 'chromeName', 'cinemagraph', 'circleAsk', 'clothTouch', 'colourStorm', 'colourWheels',
  'contextLens', 'craveMap', 'crowdCharge', 'crowdLights', 'danceTrail', 'dayInSixty', 'dishApart', 'dishTable', 'dollyZoom', 'doorClock', 'doorEye', 'dreamPlace', 'dronePreview', 'dropCurtain', 'endlessDive', 'filmChoices', 'filmPoster',
  'findEachOther', 'fitFilm', 'fitsRide', 'flameDial', 'foleyPads', 'frontRow', 'goldenSeat', 'groupMosaic', 'groupSkyline', 'groupStreet', 'hallSeat', 'holdYes', 'holoPass', 'hotSeat', 'innerWorld', 'jewelLight', 'kitchenCity',
  'lightMixer'];
const ROOT = join(import.meta.dirname, '../src'); const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? files(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);
const read = (f: string) => readFileSync(f, 'utf8'); const page = read(join(ROOT, 'screens/Engines.tsx')); const rows = page + files(join(ROOT, 'components/engines/live27')).map(read).join('\n'); const code = files(ROOT).map(read).join('\n');
const started = new Set(Object.values(D).flatMap(v => Array.isArray(v) ? v : v instanceof Set ? [...v] : v && typeof v === 'object' ? Object.entries(v).filter(([, on]) => on === true).map(([k]) => k) : []) as string[]);

test('a page of an engine opens, and stands in the list, only with a clear yes for its switch and what that stands on', () => {
  assert.match(page, /const useOn = [^\n]*\[e\.key, \.\.\.\(e\.needs \?\? \[\]\)\]\.every\(k => [^\n]*\?\.\[k\] === true\)/); assert.match(page, /on \? <Body [^\n]*: <OffNote/); assert.match(page, /return useOn\(e\) && !hid \? <Row [^\n]*: null/);   // and not hidden by the person (me3d)
  assert.match(read(join(ROOT, 'components/engines/live27/crowd.tsx')), /function Door\([\s\S]{0,140}const on = useSwitch\(k\)[\s\S]{0,260}if \(!on \|\| covered\) return null;/);
});
for (const k of KEYS) test(`${k}: one closed door`, () => {
  assert.ok(k in LIVE, 'the page of the engines does not know it'); assert.ok(!started.has(k), 'it must not stand among the parts that are on before the server answers');
  assert.doesNotMatch(code, new RegExp(`\\b${k}\\s*(!==\\s*false|\\?\\?\\s*true)`), 'a missing answer would open it');
  const row = new RegExp(`(\\bkey: |\\blive\\()'${k}',`).test(rows), place = new RegExp(`useSwitch\\('${k}'\\)|<Door k="${k}"`).test(code); assert.ok(row || place, 'no screen asks for it');
});
