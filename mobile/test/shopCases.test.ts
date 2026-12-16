import test from 'node:test';
import assert from 'node:assert/strict';
import { canSend, caseNow, casesInOrder, type ShopCase } from '../src/lib/shopCaseRules';
const c = (x: Partial<ShopCase>): ShopCase => ({ id: 'a', kind: 'warning', about: 'store', name: 'S', mistake: 'm', order: null, reason: 'r', state: 'open', penalty: null, at: 1, answerBy: 100, canAnswer: true, canAccept: true, final: false, ...x });
test('each state has its own words', () => {
  assert.deepEqual([c({}), c({ answerBy: 5 }), c({ canAccept: false }), c({ state: 'answered' }), c({ state: 'decided' }), c({ state: 'decided', final: true }), c({ state: 'dropped', final: true })].map(x => caseNow(x, 50)), ['answer', 'late', 'understood', 'reading', 'stands', 'final', 'back']);
});
test('what waits for the person comes first, then the newest', () => {
  assert.deepEqual(casesInOrder([c({ id: 'old', at: 1 }), c({ id: 'done', at: 9, state: 'decided' }), c({ id: 'new', at: 5 })], 50).map(x => x.id), ['new', 'old', 'done']);
});
test('a few letters are no answer', () => { assert.deepEqual([canSend('  ok '), canSend('The label was wrong')], [false, true]); });
