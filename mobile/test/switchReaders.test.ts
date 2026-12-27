// Switches that only the app reads: each one stands in the code that decides (not only in a comment or in the list of names), so the admin's switch does something.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
const src = new URL('../src/', import.meta.url).pathname;
const code = readdirSync(src, { recursive: true }).map(String).filter(f => /\.tsx?$/.test(f) && !/i18n|locales/.test(f) && !f.endsWith('.data.ts'))
  .map(f => readFileSync(src + f, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '')).join('\n');
const ASKED = ['addYoursWall', 'autoCollage', 'captionStyles', 'clipFeedPlus', 'designSizes', 'drawGlow', 'flipCountdown', 'hypeSlider', 'listPerson', 'mirrorLens', 'myDayMonthPdf', 'peekHold', 'photoBooth',
  'rajiEverywhere', 'rajiHelp', 'rajiTalkOver', 'storyTurns', 'swipeSplit'];
for (const k of ASKED) test(`${k} is asked before its part is shown`, () => assert.match(code, new RegExp(`\\.${k}\\s*(===|!==)\\s*true|(useSwitch|useEngine|useEngineRun|engineOn|isOn|on|has)\\(\\s*(\\w+,\\s*)?'${k}'`)));
test('the form filler asks its switch in the list of its page', () => { const page = readFileSync(src + 'screens/RajiLife.tsx', 'utf8'); assert.match(page, /const KEYS = \[[^\]]*'rajiFormFill'\] as const/); assert.match(page, /, ff\] = KEYS\.map\(k => useSwitch\(k\)\)/); assert.match(page, /\{ff \?|\bff &&/); });
