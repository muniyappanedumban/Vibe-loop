import test from 'node:test';
import assert from 'node:assert/strict';
import { heldLines, isKnown, listed, rs } from '../src/lib/payoutTax';
const en = (_: string, e: string) => e;

test('nobody signs before the server has answered for exactly this amount', () => {
  assert.equal(isKnown(false, null, 500), true); assert.equal(isKnown(undefined, null, 500), true);      // no tax rule: as before
  assert.equal(isKnown(true, null, 500), false); assert.equal(isKnown(true, { on: true, amount: 50000, tax: 500, net: 49500 }, 500), true);
  assert.equal(isKnown(true, { on: true, amount: 50000, tax: 500, net: 49500 }, 501), false); assert.equal(isKnown(true, { on: false }, 700), true);
});
test('what is held back, what arrives and why', () => {
  assert.deepEqual(heldLines(en, { on: true, amount: 100000, tax: 10050, net: 89950 }), { held: '₹100.50', get: '₹899.50', why: 'We pay this tax to the government in your name. It shows in your income tax account.' });
  assert.match(heldLines(en, { on: true, amount: 100000, tax: 0, net: 100000 })!.why, /^No tax/); assert.equal(heldLines(en, { on: false }), null);
});
test('a payout in the list says what was sent; one without tax looks as before', () => {
  assert.deepEqual(listed(en, { amount: 1000, tax: 100.5, net: 899.5 }), { sent: '₹899.50', note: '₹100.50 tax (TDS) held back' }); assert.equal(listed(en, { amount: 1000 }), null); assert.equal(rs(123456700), '₹12,34,567');
});
