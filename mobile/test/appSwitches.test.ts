// Switches that only the app reads. Each part is on its own screen, so what is held here is the one thing they share: without a clear "on" from the server
// the part is closed, and some screen really asks for it. What the part does is tested beside its code (see launch_proofs, "also"), where it has a rule of its own.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import { join } from 'node:path';
import * as D from '../src/lib/defaultFeatures.ts';

const CLOSED = ['callControlsAutoHide', 'callLogSwipe', 'callMissedLabel', 'callScreenShare', 'callSwipeAnswer', 'chatDateChips', 'chatUnreadDivider', 'draftLabel', 'fanTally', 'hubTabs', 'mineSearch', 'mojiFavs', 'motionPreview',
  'permissionExplain', 'quietKeyboard', 'resumeScreen', 'saathiSources', 'saathiSuggest', 'searchJump', 'settingsReset', 'shopGoodsFirst', 'speakUpVoice', 'starUnstar', 'ticketAutoCategory', 'vaultTap', 'viewOnceMark',
  'viewerSwipeDown', 'wanderVisited', 'chatAutoBackup', 'chatLayoutV2', 'glowMessages', 'webSealOpenApp', 'talkCard', 'learnRouteGlow', 'videosSideVolume', 'trayDrag', 'view360Sphere', 'shareReceive', 'signinCinema', 'glowNearby', 'mapChoice', 'dineIn', 'voiceMode', 'adworks.appeals',
  'myDayMonthPdf', 'designSizes', 'listPerson', 'rajiEverywhere', 'rajiFormFill', 'rajiHelp', 'rajiTalkOver', 'drawGlow', 'peekHold'];
const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? files(join(d, e.name)) : /\.tsx?$/.test(e.name) ? [join(d, e.name)] : []);
const ROOT = join(import.meta.dirname, '../src'); const code = files(ROOT).map(f => readFileSync(f, 'utf8')).join('\n');
const started = new Set(Object.values(D).flatMap(v => Array.isArray(v) ? v : v instanceof Set ? [...v] : v && typeof v === 'object' ? Object.entries(v).filter(([, on]) => on === true).map(([k]) => k) : []) as string[]);

for (const k of CLOSED) test(`${k}: closed without a clear yes, and asked by a screen`, () => {
  assert.ok(!started.has(k), 'it must not stand among the parts that are on before the server answers');
  assert.doesNotMatch(code, new RegExp(`\\b${k}\\s*(!==\\s*false|\\?\\?\\s*true)`), 'a missing answer would open it');
  assert.match(code, new RegExp(`\\b${k}\\s*([!=]==\\s*true|\\)\\s*===\\s*true)|(useSwitch|useFeature|isOn|flagOn|swOn|useOn)\\([^)\\n]*'${k}'|'${k}'(?: as never)?\\]`), 'no screen asks for it');
});
