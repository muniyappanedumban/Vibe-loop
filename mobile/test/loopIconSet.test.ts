import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LOOP_FOR, LOOP_PATH, LOOP_SET } from '../src/components/loopIconSet';
test('the confirmed LoopVib set: 10 groups, every mapped icon exists, Icon draws it only behind lookCompact', () => {
  assert.equal(Object.keys(LOOP_SET).length, 10);
  for (const [k, v] of Object.entries(LOOP_FOR)) assert.ok(LOOP_PATH[v], `${k} -> ${v}`);
  const src = readFileSync('src/components/Icon.tsx', 'utf8');
  assert.match(src, /useFeature\('lookCompact'\)/); assert.match(src, /clean && !worn && LOOP_FOR\[name\]/);
});
test('icons-4: with lookCompact on, every icon name comes from the set (only the flag, the two Dharmapuri marks and the autoplay arrow keep their art)', async () => {
  const { LOOP_OWN } = await import('../src/components/loopIconSet');
  const src = readFileSync(new URL('../src/components/Icon.tsx', import.meta.url), 'utf8');
  const names = [...src.slice(src.indexOf('type OwnIcon'), src.indexOf(';', src.indexOf('type OwnIcon'))).matchAll(/'(\w+)'/g)].map(m => m[1]);
  assert.ok(names.length > 60);
  const missing = names.filter(n => !LOOP_OWN.has(n) && !LOOP_FOR[n]);
  assert.deepEqual(missing, []);
  for (const n of names) if (LOOP_FOR[n]) assert.ok(LOOP_PATH[LOOP_FOR[n]], n);
});
