import test from 'node:test'; import assert from 'node:assert/strict';
import { canTry, trialDay } from '../src/lib/trialVideos';
const D = 86_400_000;
test('the day of a trial', () => { assert.deepEqual(trialDay(0, 3 * D, 10), { n: 1, all: 3 }); assert.deepEqual(trialDay(0, 3 * D, D + 5), { n: 2, all: 3 }); assert.deepEqual(trialDay(0, 3 * D, 9 * D), { n: 3, all: 3 }); });
test('only one public video, posted now', () => {
  const x = { story: false, kind: 'video', many: false, audience: 'public', planned: false, collab: '', online: true };
  assert.equal(canTry(true, x), true); assert.equal(canTry(false, x), false);
  for (const y of [{ story: true }, { kind: 'image' }, { many: true }, { audience: 'circle' }, { planned: true }, { collab: '@a' }, { online: false }]) assert.equal(canTry(true, { ...x, ...y }), false);
});
