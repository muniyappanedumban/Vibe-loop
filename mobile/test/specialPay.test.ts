import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canPay } from '../src/lib/special';
const DAY = 86_400_000; const fee = { amount: 9900, gst: 1510, place: null, days: 30 };
test('a payment page opens only when paying is the one thing missing, or a paid period ends soon', () => {
  assert.equal(canPay({ state: 'proof', missing: ['fee'], fee, paidUntil: null }, 0), true);
  assert.equal(canPay({ state: 'proof', missing: ['phone', 'fee'], fee, paidUntil: null }, 0), false);
  assert.equal(canPay({ state: 'proof', missing: ['fee'], fee: null, paidUntil: null }, 0), false);
  assert.equal(canPay({ state: 'on', missing: [], fee, paidUntil: 20 * DAY }, 0), false);
  assert.equal(canPay({ state: 'on', missing: [], fee, paidUntil: 5 * DAY }, 0), true);
  assert.equal(canPay({ state: 'asked', missing: [], fee, paidUntil: null }, 0), false);
});
