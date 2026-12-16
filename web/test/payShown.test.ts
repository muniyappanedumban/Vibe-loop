import test from 'node:test';
import assert from 'node:assert/strict';
import { payShown } from '../src/payShown.ts';
test('a payment is seen only when the server lists its kind', () => {
  for (const c of [null, undefined, {}, { pay: null }, { pay: {} }, { pay: { shown: 'ad_topup' } }, { pay: { shown: ['subscription'] } }]) assert.equal(payShown(c, 'ad_topup'), false);
  assert.equal(payShown({ pay: { shown: ['ad_topup'] } }, 'ad_topup'), true);
});
