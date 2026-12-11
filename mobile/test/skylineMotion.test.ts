// R190 Skyline motion: the tokens reuse the one motion scale (no new timings), and heavy motion stays still on low-end phones
// unless the admin allows it (motion.heavyLowEnd, default OFF).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow.ts';

test('every Skyline motion takes its duration from the shared scale (DUR or SCALE), never a number', () => {
  // motionTokens imports react-native (Easing), so the file is read, not imported
  const src = readFileSync(new URL('../src/theme/motionTokens.ts', import.meta.url), 'utf8');
  const block = src.slice(src.indexOf('export const SKYLINE_MOTION'), src.indexOf('} as const;', src.indexOf('export const SKYLINE_MOTION')));
  const durs = [...block.matchAll(/dur: ([^,]+),/g)].map(m => m[1].trim());
  assert.ok(durs.length >= 8);
  for (const d of durs) assert.match(d, /^(DUR|SCALE)\.[a-z]+$/, d);
});

test('heavy motion: still on a low-end phone unless the admin allows it; normal phones and light motion unchanged', () => {
  const heavy = { key: 'x.heavy', area: 'a', default: true, heavy: true }, light = { key: 'x.light', area: 'a', default: true };
  assert.equal(placeAllowed(heavy, {}, 'x.heavy', false, undefined, true), false);
  assert.equal(placeAllowed(heavy, { motion: { heavyLowEnd: true } }, 'x.heavy', false, undefined, true), true);
  assert.equal(placeAllowed(heavy, {}, 'x.heavy', false, undefined, false), true);
  assert.equal(placeAllowed(light, {}, 'x.light', false, undefined, true), true);
  assert.equal(placeAllowed(heavy, { motion: { heavyLowEnd: true } }, 'x.heavy', true, undefined, true), false);   // Reduce Motion still wins
});

import { isLowEndFrom } from '../src/lib/deviceClass.ts';
test('R190 low-end: under 3 GB or before 2018; unknown = not low-end', () => {
  const G = 1024 ** 3;
  assert.deepEqual([isLowEndFrom(2 * G, 2022), isLowEndFrom(4 * G, 2016), isLowEndFrom(4 * G, 2021), isLowEndFrom(null, null), isLowEndFrom(0, 0), isLowEndFrom(undefined, 2019)], [true, true, false, false, false, false]);
});

import { greeting, PLAIN } from '../src/lib/delight.ts';
test('M87 greeting: off = the plain line; on = a line for the part of day, the same all day', () => {
  for (const h of [0, 8, 13, 19, 23]) assert.deepEqual(greeting(h, 5, false), ['home.greet', PLAIN(h)]);
  assert.match(greeting(8, 1, true)[0], /^delight\.m/); assert.match(greeting(14, 1, true)[0], /^delight\.a/); assert.match(greeting(19, 1, true)[0], /^delight\.e/); assert.match(greeting(2, 1, true)[0], /^delight\.n/);
  assert.deepEqual(greeting(8, 7, true), greeting(8, 7, true)); assert.notDeepEqual(greeting(8, 0, true), greeting(8, 1, true));
});
