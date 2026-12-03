import { test } from 'node:test';
import assert from 'node:assert/strict';
import { levels, needsText, withRule } from '../src/trustRules.ts';

test('R123: one rule changes, the others stay', () => {
  const now = { business: { pan: { glow: 'needed' as const, hush: 'off' as const } }, just_me: {} };
  assert.deepEqual(withRule(now, 'business', 'pan', 'hush', 'optional'), { business: { pan: { glow: 'needed', hush: 'optional' } }, just_me: {} });
  assert.deepEqual(withRule({}, 'business', 'bank', 'glow', 'needed'), { business: { bank: { glow: 'needed' } } });
});
test('R123: what can never be needed is not offered', () => {
  for (const [p, i] of [['just_me', 'pan'], ['business', 'gstin'], ['business', 'udyam']]) assert.ok(!levels(p, i).includes('needed'));
  assert.ok(levels('business', 'pan').includes('needed'));
});
test('R132 screen 16: every group is needed, any one of a group is enough', () => {
  assert.equal(needsText([['realmark'], ['gstin', 'business_reg']]), 'Realmark check, and GST or Business registration');
  assert.equal(needsText([['eci_certificate']]), 'Eci certificate'); for (const none of [null, [], [[]]]) assert.equal(needsText(none), 'Nothing');
});
