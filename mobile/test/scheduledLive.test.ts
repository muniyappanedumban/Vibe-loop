import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validWhen, canStart, startsIn } from '../src/lib/scheduledLive';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const now = 1_000_000_000_000;
test('ONE LIST 1016: same windows as the server', () => {
  assert.equal(validWhen(now + 4 * 60_000, now), false); assert.equal(validWhen(now + 5 * 60_000, now), true);
  assert.equal(validWhen(now + 31 * 86_400_000, now), false);
  assert.equal(canStart(now + 16 * 60_000, now), false); assert.equal(canStart(now + 15 * 60_000, now), true);
  assert.equal(startsIn(now + 125 * 60_000, now), 'in 2h 5m'); assert.equal(startsIn(now - 1, now), 'now');
});
test('Live Lane uses the server list only when the admin switched scheduledLive on; Go live opens the room like a normal start', () => {
  const s = __RFS('src/screens/LiveLane.tsx', 'utf8');
  assert.match(s, /features\.scheduledLive === true/); assert.match(s, /navigate\('LiveRoom', \{ id: r\.id, live: r \}\)/);
});
