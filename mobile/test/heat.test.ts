// RAJI heat check (rajiHeatCheck, OFF): the rule that decides when the on-phone model rests.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { isHot } from '../src/lib/heatRule.ts';

test('off or no reader: never hot', () => { assert.equal(isHot(false, { level: 6, batteryC: 60 }), false); assert.equal(isHot(true, null), false); });
test('on: hot by level or battery, cool otherwise', () => {
  assert.equal(isHot(true, { level: 3, batteryC: 30 }), true);
  assert.equal(isHot(true, { level: 0, batteryC: 46 }), true);
  assert.equal(isHot(true, { level: 1, batteryC: 38 }), false);
});
