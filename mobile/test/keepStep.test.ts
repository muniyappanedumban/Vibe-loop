import test from 'node:test';
import assert from 'node:assert/strict';
import { pause, stay, waits } from '../src/shop/keepStep.ts';

test('only a missing connection is tried again', () => {
  assert.equal(waits({ status: 0 }), true); assert.equal(waits(new TypeError('Network request failed')), true);
  for (const s of [400, 401, 404, 409, 422, 429, 500, 503]) assert.equal(waits({ status: s }), false); assert.equal(waits(new Error('x')), false); assert.equal(waits(null), false);
});
test('the pauses grow and stop at half a minute', () => { assert.deepEqual([0, 1, 2, 3, 4, 50].map(pause), [3000, 6000, 12000, 24000, 30000, 30000]); });
test('a hand-over with a code or cash is not done before the server said so', () => {
  assert.equal(stay({ to: 'delivered' }), true); assert.equal(stay({ to: 'picked', code: '1234' }), true); assert.equal(stay({ to: 'picked', cashPaise: 100 }), true); assert.equal(stay({ to: 'at_door' }), false); assert.equal(stay({ to: 'picked' }), false);
});
