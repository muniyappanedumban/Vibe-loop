import test from 'node:test';
import assert from 'node:assert/strict';
import { layerKey, withSwitch, changes, personProblem, say } from '../src/settingsTools.ts';

test('who a change is for becomes the server name, or nothing', () => {
  assert.equal(layerKey('base', ''), 'base');
  assert.equal(layerKey('user', ' usr_riya '), 'user:usr_riya'); assert.equal(layerKey('user', 'a b'), null);
  assert.equal(layerKey('role', 'Creator'), 'role:creator'); assert.equal(layerKey('role', 'x'), null);
  assert.equal(layerKey('city', 'Navi Mumbai'), 'city:navi-mumbai'); assert.equal(layerKey('city', 'சென்னை'), null);
  assert.equal(layerKey('device', 'ios'), 'device:ios'); assert.equal(layerKey('device', 'tv'), null);
});

test('one switch is set or cleared without touching the rest', () => {
  const live = { features: { a: true }, theme: { x: 1 } };
  const d = withSwitch(live, 'b', false);
  assert.deepEqual(d, { features: { a: true, b: false }, theme: { x: 1 } }); assert.deepEqual(live.features, { a: true });
  assert.deepEqual(withSwitch(withSwitch(live, 'a', null), 'zz', null), { theme: { x: 1 } });
});

test('the review lists only what changes', () => {
  assert.deepEqual(changes({ features: { a: true, b: false } }, { features: { a: true, b: true, c: false } }),
    [{ key: 'b', was: false, now: true }, { key: 'c', was: null, now: false }]);
  assert.deepEqual(changes({}, {}), []); assert.equal(say(null), 'not set here'); assert.equal(say(false), 'off');
});

test('a person can only be switched off', () => {
  assert.equal(personProblem('user:u1', { features: { a: false, b: true } }), 'b');
  assert.equal(personProblem('user:u1', { features: { a: false } }), null);
  assert.equal(personProblem('role:creator', { features: { b: true } }), null);
});
