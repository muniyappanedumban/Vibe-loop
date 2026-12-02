// R113: motion places marked "not applicable" (their element doesn't exist on their screen) stay in the catalogue but can never be
// switched on, whatever the server says; each has a reason.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ALL_KEYS, NOT_APPLICABLE, enabledKeys } from '../src/motion/runtime.ts';

const na = Object.keys(NOT_APPLICABLE);
test('every N/A key is a real catalogue key with a screen and a reason (kept, not deleted)', () => {
  assert.equal(na.length, 86);
  for (const k of na) { assert.ok(ALL_KEYS.includes(k), k); assert.ok(NOT_APPLICABLE[k].reason.length > 5 && NOT_APPLICABLE[k].screen, k); }
  assert.equal(ALL_KEYS.length, 369);   // 326 R72 + 43 R132 (none of the R132 ones is N/A: each has a real element)
});
test('switching every place on never turns an N/A place on', () => {
  const on = enabledKeys({ motion: { places: Object.fromEntries(ALL_KEYS.map(k => [k, true])) } });
  assert.equal(on.filter(k => k in NOT_APPLICABLE).length, 0);
  assert.equal(on.length, 369 - 86);
});
