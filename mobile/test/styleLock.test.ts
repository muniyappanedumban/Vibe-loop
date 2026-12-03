// Style lock: one look for every post of a campaign.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { lockProblem, nameOk, usable, type Lock, type Locks } from '../src/lib/styleLockRule.ts';
const L: Lock = { lens: 'warm', look: 'goldenhour', font: 'neon', color: '#FFD24A' }, o = { lenses: ['none', 'warm'], looks: ['goldenhour'], fonts: ['pop', 'neon'] };
test('a saved style is used whole', () => assert.deepEqual(usable(L, o), L));
test('what staff turned off, or is broken, is left out', () => assert.deepEqual(usable({ ...L, lens: 'gone', look: '', color: 'red' }, o), { font: 'neon' }));
test('names: Indian scripts yes, markup no', () => { for (const n of ['Diwali 2026', 'दिवाली', 'தீபாவளி']) assert.ok(nameOk(n), n); for (const n of ['a', '<b>x', 'x'.repeat(41)]) assert.ok(!nameOk(n), n); });
test('20 at most, but an existing one can still be changed', () => { const full: Locks = Object.fromEntries(Array.from({ length: 20 }, (_, i) => [`c${i}`, L]));
  assert.equal(lockProblem(full, 'new'), 'full'); assert.equal(lockProblem(full, 'c3'), null); assert.equal(lockProblem({}, 'x'), 'name'); });
