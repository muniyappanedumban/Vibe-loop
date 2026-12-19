import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LOOP_FOR, LOOP_PATH, LOOP_SET } from '../src/components/loopIconSet';
test('the confirmed LoopVib set: 10 groups, every mapped icon exists, Icon draws it only behind lookCompact', () => {
  assert.equal(Object.keys(LOOP_SET).length, 10);
  for (const [k, v] of Object.entries(LOOP_FOR)) assert.ok(LOOP_PATH[v], `${k} -> ${v}`);
  const src = readFileSync('src/components/Icon.tsx', 'utf8');
  assert.match(src, /useFeature\('lookCompact'\)/); assert.match(src, /clean && LOOP_FOR\[name\]/);
});
