import { test } from 'node:test'; import assert from 'node:assert/strict';
import { testStep, type OwnTestView } from '../src/ownTest';
const v = (t: object | null) => ({ amount: 100, can: true, locked: false, stopped: false, test: t && { orderId: 'ord_1', amount: 100, at: 1, status: 'created', back: 0, coming: 0, ...t } }) as OwnTestView;
test('it says "works" only when the server has the payment as paid', () => {
  assert.equal(testStep(v(null)), 'none'); assert.equal(testStep(v({})), 'pay'); assert.equal(testStep(v({ check: 'waiting' })), 'check'); assert.equal(testStep(v({ check: 'refused' })), 'again');
  assert.equal(testStep(v({ status: 'expired' })), 'over'); assert.equal(testStep(v({ status: 'expired', check: 'waiting' })), 'check'); assert.equal(testStep(v({ status: 'paid', check: 'paid' })), 'paid');
  assert.equal(testStep(v({ status: 'paid', coming: 100 })), 'paid'); assert.equal(testStep(v({ status: 'refunded', back: 100 })), 'back');
});
