import { test } from 'node:test'; import assert from 'node:assert/strict';
import { isGive } from '../src/lib/planGive.ts';
import { historyWords } from '../src/lib/myPlan.ts';
test('only a real answer is shown', () => {
  assert.ok(isGive({ on: true, canGive: true, why: null, offered: null, got: null }));
  assert.ok(isGive({ on: true, canGive: false, why: null, offered: null, got: { id: 's', from: 'a', planName: 'P', until: 1, offerEnds: 2 } }));
  for (const x of [null, {}, [], 'x', { on: true }, { on: true, canGive: true, offered: {}, got: null }, { on: true, canGive: true, offered: null, got: { id: 's' } }]) assert.equal(isGive(x), false);
  assert.ok(historyWords('given'));
});
