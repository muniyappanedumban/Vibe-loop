import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cards, dayPrices, longsOf, typedPaise } from '../src/lib/planLengths.ts';
const p = (id: string, period: string, of?: string) => ({ id, period, of, price: { amount: 1, display: '₹1' } });
const A = [p('a', 'month', 'a'), p('one', '1d'), p('a--year', 'year', 'a'), p('b', 'month', 'b'), p('b--quarter', 'quarter', 'b')];
test('without lengths every plan stays a card, in its order', () => { const old = [p('x', 'month'), p('y', 'year')]; assert.deepEqual(longsOf(old), []); assert.equal(cards(old, 'year'), old); assert.equal(cards(A, null), A); });
test('one card for each plan, in the chosen length or the nearest one', () => {
  assert.deepEqual(longsOf(A), ['month', 'quarter', 'year']);
  assert.deepEqual(cards(A, 'month').map(x => x.id), ['a', 'one', 'b']); assert.deepEqual(cards(A, 'year').map(x => x.id), ['a--year', 'one', 'b--quarter']); assert.deepEqual(cards(A, 'quarter').map(x => x.id), ['a', 'one', 'b--quarter']);
});
test('My Day: only lengths with a price, the yearly one after its discount, as the server counts it', () => {
  assert.deepEqual(dayPrices({ month: 9900, year: 99_999, discountPct: 10 }), [{ long: 'month', amount: 9900 }, { long: 'year', amount: 99_999 - 9999 }]); assert.deepEqual(dayPrices({ month: 0, quarter: 0, year: 0 }), []); assert.deepEqual(dayPrices({ quarter: 25_000 }), [{ long: 'quarter', amount: 25_000 }]);
});
test('a price in rupees becomes whole paise', () => { assert.deepEqual(['49', '49.5', '0', ' 12.05 ', '', '1,000', '-5', '1.234', 'abc'].map(typedPaise), [4900, 4950, 0, 1205, null, null, null, null, null]); });
