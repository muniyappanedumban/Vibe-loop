import { test } from 'node:test'; import assert from 'node:assert/strict';
import { sayVal, typedOf, valuesOf, type Field } from '../src/ruleChanges.ts';
const F: Field[] = [{ key: 'a.price', label: 'Plus', unit: 'paise', value: 9900, people: 2 }, { key: 'b.price', label: 'Pro', unit: 'paise', value: null, people: 0 }, { key: 'c', label: 'Trial', unit: 'days', value: 7, people: null }, { key: 'd', label: 'On sale', unit: 'yes', value: true, people: null }, { key: 'fee', label: 'Fee', unit: 'percent', value: 10, people: null }];
test('only what differs, in paise', () => {
  assert.deepEqual(valuesOf(F, { 'a.price': '99', c: '7', d: 'yes' }), { values: {}, wrong: '' });
  assert.deepEqual(valuesOf(F, { 'a.price': '129.50', 'b.price': '10', c: '14', d: 'no', fee: '12.5' }).values, { 'a.price': 12950, 'b.price': 1000, c: 14, d: false, fee: 12.5 });
});
test('a wrong value is said and not sent', () => { for (const t of [{ 'a.price': 'abc' }, { c: '1.5' }, { c: '' }, { fee: '80' }] as Record<string, string>[]) { const r = valuesOf(F, t); assert.ok(r.wrong); assert.deepEqual(r.values, {}); } });
test('words', () => { assert.equal(sayVal(12950, 'paise'), '₹129.5'); assert.equal(sayVal(null, 'paise'), 'no price'); assert.equal(sayVal(1, 'days'), '1 day'); assert.equal(typedOf(F[1]), ''); });
