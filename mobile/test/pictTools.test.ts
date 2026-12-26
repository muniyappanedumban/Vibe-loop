import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { counted } from '../src/lib/thingRules.ts';
test('every kind of thing the server can name has its word in the app', () => {
  const py = readFileSync('../backend/app/see_files.py', 'utf8'); const all = [...py.slice(py.indexOf('THINGS = ('), py.indexOf(').split()')).matchAll(/"([^"]*)"/g)].map(m => m[1]).join(' ').trim().split(/\s+/); assert.equal(all.length, 80);
  const src = readFileSync('src/lib/thingNames.ts', 'utf8'); for (const k of all) assert.ok(src.includes(`${k}: () => $t('app.lib.thingNames.${k}', '`), k);
});
test('things are told once, with their number', () => { assert.deepEqual(counted(['person', 'ball', 'person']), [['person', 2], ['ball', 1]]); assert.deepEqual(counted([]), []); });
test('each part is only there with its switch', () => {
  const tools = readFileSync('src/components/PhotoTools.tsx', 'utf8'), checks = readFileSync('src/components/MediaChecks.tsx', 'utf8'); for (const k of ['newBackground', 'thingPlaces']) assert.ok(tools.includes(`useSwitch('${k}')`)); for (const k of ['pictureCheck', 'brandCheck', 'soundCheck', 'openingGuess', 'voiceTurns']) assert.ok(checks.includes(`useSwitch('${k}')`));
  assert.ok(tools.includes('if (!back && !things) return null') && checks.includes('if (!list && !first && !who) return null'));
});
