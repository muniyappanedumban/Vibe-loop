import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fits, isMore, isSeatQuote, nextOf, span, within } from '../src/lib/planSeats.ts';
const step = { from: 1, to: 5, price: { amount: 5000, display: '₹50' } };
test('only an answer that can be read is shown', () => {
  assert.equal(isMore({ included: 0, most: 5, kind: 'graduated', steps: [step] }), true); assert.equal(isMore(undefined), false); assert.equal(isMore({ most: 0, steps: [step] }), false); assert.equal(isMore({ most: 5, steps: [] }), false); assert.equal(isMore({ most: 5, steps: [{ from: 1, to: 5 }] }), false);
  assert.equal(isSeatQuote({ extra: 2, amount: 100, display: '₹1', seats: { display: '₹1' } }), true); assert.equal(isSeatQuote({ extra: 2, amount: '100', display: '₹1', seats: {} }), false);
});
test('the number stays between nobody and the most', () => { assert.deepEqual([within(-1, 5), within(3, 5), within(9, 5), within(NaN, 5), within(2.7, 5)], [0, 3, 5, 0, 2]); });
test('a late price is not used for another number', () => { const q = { extra: 2, people: 2, amount: 1, display: '', seats: { amount: 0, display: '' } }; assert.equal(fits(q, 2), true); assert.equal(fits(q, 3), false); assert.equal(fits(null, 0), false); });
test('words of a step and the number of the next payment', () => { assert.equal(span(step, '{a} to {b}'), '1 to 5'); assert.equal(span({ from: 6, to: 6 }, '{a} to {b}'), '6'); assert.equal(nextOf({ included: 0, extra: 4, next: null, most: 9 }), 4); assert.equal(nextOf({ included: 0, extra: 4, next: 0, most: 9 }), 0); });
