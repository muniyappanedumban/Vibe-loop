import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LENSES_USED, partOf, pickLens } from '../src/lib/moodPick.ts';
const read = (f: string) => readFileSync(f, 'utf8'); const keys = [...read('src/components/Lens.tsx').matchAll(/\{ key: '([a-z]+)'/g)].map(m => m[1]);
test('every lens it can pick exists', () => { for (const k of LENSES_USED) assert.ok(keys.includes(k), k); });
test('the mood, the hour and the weather each change the pick', () => {
  assert.notEqual(pickLens('Happy', 12, null, keys), pickLens('Emotional', 12, null, keys));
  assert.notEqual(pickLens('Relaxing', 12, 'rain', keys), pickLens('Relaxing', 12, 'sun', keys));
  assert.notEqual(pickLens('', 8, null, keys), pickLens('', 23, null, keys)); assert.deepEqual([4, 5, 10, 16, 20].map(partOf), ['night', 'morning', 'day', 'evening', 'night']);
});
test('only allowed lenses; another tap gives another one; none allowed = none', () => {
  assert.equal(pickLens('Happy', 12, 'sun', ['none', 'peach']), 'peach'); assert.equal(pickLens('Happy', 12, null, ['none']), null);
  const seen: string[] = []; for (let i = 0; i < 5; i++) seen.push(pickLens('Happy', 12, null, keys, seen)!); assert.equal(new Set(seen).size, 5);   // not back and forth between two (vibeloop3)
  assert.equal(pickLens('Happy', 12, null, ['peach', 'citrus'], ['peach', 'citrus']), 'peach');
});
test('strict switch, OFF on the server, and the create screen offers it with the lenses it shows', () => {
  assert.match(read('src/components/MoodPick.tsx'), /moodPick === true/); assert.match(read('../backend/app/config_resolver.py'), /setdefault\("moodPick", False\)/);
  assert.match(read('src/screens/Studio.tsx'), /<MoodPick mood=\{mood\} lens=\{lens\} allowed=\{lenses\.filter\(l => offeredFor\(l\.key, local\?\.kind\)\)/);
});
