import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ITEMS, levelsFor, mergeEdit, professionId, type Professions } from '../src/professionRules.ts';

const doc = { label: 'Doctor', enabled: true, items: { professional_licence: 'needed' } } as const;
test('R128: GST and Udyam can never be Needed; R127: no 18+ check is offered', () => {
  for (const k of ['gstin', 'udyam']) assert.deepEqual(levelsFor(k), ['optional', 'off']);
  assert.ok(levelsFor('pan').includes('needed')); assert.ok(!ITEMS.some(([k]) => k === 'adult_area'));
});
test('profession ids match what the server accepts', () => {
  assert.equal(professionId('Chartered accountant'), 'chartered_accountant'); assert.equal(professionId('  Doctor! '), 'doctor');
  for (const bad of ['', 'x', '9 to 5', '!!']) assert.equal(professionId(bad), null);
});
test('a save keeps other people\'s changes and refuses a clash on the same profession', () => {
  const loaded: Professions = { doctor: doc }, next = { ...doc, enabled: false };
  const fresh: Professions = { doctor: { ...doc }, lawyer: { label: 'Lawyer', enabled: true, items: {} } };
  assert.deepEqual(mergeEdit(fresh, loaded, 'doctor', next).professions, { ...fresh, doctor: next });   // lawyer, added meanwhile, survives
  assert.equal(mergeEdit({ doctor: { ...doc, label: 'Physician' } }, loaded, 'doctor', next).conflict, true);
  assert.equal(mergeEdit({ teacher: doc }, {}, 'teacher', next).conflict, true);                          // both added the same one
});
