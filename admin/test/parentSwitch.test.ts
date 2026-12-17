import test from 'node:test';
import assert from 'node:assert/strict';
import { cityKey, pickOf, withPick } from '../src/parentSwitch.ts';

test('only this one rule changes, and an empty layer goes', () => {
  const l = { features: { calls: true }, safety: { ageGate: true, parentalConsent: false } };
  assert.equal(pickOf(l), 'off'); assert.deepEqual(withPick(l, 'on'), { features: { calls: true }, safety: { ageGate: true, parentalConsent: true } }); assert.deepEqual(withPick(l, 'same'), { features: { calls: true }, safety: { ageGate: true } });
  assert.equal(pickOf(undefined), 'same'); assert.equal(withPick({ safety: { parentalConsent: true } }, 'same'), null); assert.equal(l.safety.parentalConsent, false);
});
test('a city is written the way the server reads it', () => { assert.equal(cityKey(' New Delhi '), 'city:new-delhi'); assert.equal(cityKey('x'), null); assert.equal(cityKey('a:b'), null); });
