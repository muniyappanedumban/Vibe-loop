import { test } from 'node:test';
import assert from 'node:assert/strict';
import { changes, keyOf, rupeesOf, type LenPlan } from '../src/planTerms.ts';
const P: LenPlan = { id: 'std_monthly', name: 'Monthly', active: true, own: 'month', graceDays: null, lengths: [{ length: 'month', name: 'One month', id: 'std_monthly', price: 9900, active: true, people: 3 }, { length: 'quarter', name: 'Three months', price: null, active: false, people: 0 }, { length: 'year', name: 'One year', price: null, active: false, people: 0 }] };
const k = (i: number) => keyOf(P, P.lengths[i]);
test('only what was changed is sent, in paise', () => {
  assert.deepEqual(changes([P], { [k(0)]: { price: '99', active: true } }), { items: [], wrong: '' }); assert.equal(rupeesOf(9950), '99.5'); assert.equal(rupeesOf(null), '');
  assert.deepEqual(changes([P], { [k(1)]: { price: '270.50', active: true } }).items, [{ planId: 'std_monthly', length: 'quarter', price: 27050, active: true }]);
  assert.deepEqual(changes([P], { [k(0)]: { price: '', active: false } }).items, [{ planId: 'std_monthly', length: 'month', price: null, active: false }]);
});
test('a price that is no price, and a sale without a price, are said and not sent', () => { for (const [v, on] of [['abc', false], ['0.5', true], ['', true]] as const) { const r = changes([P], { [k(2)]: { price: v, active: on } }); assert.equal(r.items.length, 0); assert.match(r.wrong, /^Monthly, one year: type/); } });
