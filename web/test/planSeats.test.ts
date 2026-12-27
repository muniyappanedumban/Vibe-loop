import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fits, isMore, isSeatQuote, span, within } from '../src/planSeats.ts';
const step = { from: 1, to: 5, price: { amount: 5000, display: '₹50' } }, q = { extra: 2, people: 2, amount: 19900, display: '₹199', seats: { amount: 10000, display: '₹100' } };
test('nothing is offered without steps from the server', () => { for (const x of [undefined, null, {}, { most: 0, steps: [step] }, { most: 5, steps: [] }, { most: 5, steps: [{}] }]) assert.equal(isMore(x), false); assert.equal(isMore({ included: 0, most: 5, kind: 'graduated', steps: [step] }), true); });
test('a number stays inside what is sold', () => { assert.deepEqual([within(NaN, 5), within(9, 5), within(-1, 5), within(3.7, 5)], [0, 5, 0, 3]); assert.equal(span(step), 'Person 1 to 5'); assert.equal(span({ from: 6, to: 6 }), 'Person 6'); });
test('a price counts only for the number it was asked for', () => { assert.ok(isSeatQuote(q) && fits(q, 2) && !fits(q, 3) && !fits(null, 0)); assert.equal(isSeatQuote({ extra: 2 }), false); });
test('there is one payment: the plan page sends it, the people part only asks the price', () => {
  const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  assert.doesNotMatch(src('morePeople.tsx'), /subscribe|POST/); assert.equal((src('adsPlan.tsx').match(/\/money\/subscribe/g) ?? []).length, 1);
});
