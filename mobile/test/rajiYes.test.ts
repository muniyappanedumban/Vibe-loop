import test from 'node:test';
import assert from 'node:assert/strict';
import { cost, left, yesBody } from '../src/lib/rajiYes';
test('cost and time are plain words, and an ended request says 0', () => {
  assert.equal(cost(), '₹0'); assert.equal(cost(150000), '₹1,500');
  assert.deepEqual(left(7_300_000, 0), { n: 2, unit: 'h' }); assert.deepEqual(left(61_000, 0), { n: 2, unit: 'min' }); assert.deepEqual(left(5, 10), { n: 0, unit: 'min' }); assert.equal(left(undefined, 0), null);
});
test('the mark goes with the yes only when there is one', () => { assert.deepEqual(yesBody({ fp: 'a' }), { fp: 'a' }); assert.equal(yesBody({}), undefined); });
