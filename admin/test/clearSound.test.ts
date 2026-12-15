import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FIELDS, SWITCHES, loud, rangeChanges, rangeError } from '../src/clearSound.ts';

const r = { volumeMax: 200, headphonesMax: 150, volumeStep: 10, volumeStart: 100, pictureMax: 200, pictureStep: 25 };
test('the standard range is fine; a number outside the limits or half typed is not', () => {
  assert.equal(rangeError(r), null); assert.match(rangeError({ ...r, volumeMax: 205 })!, /100 to 200/); assert.match(rangeError({ ...r, volumeStep: NaN })!, /5 to 25/);
  assert.match(rangeError({ ...r, volumeMax: 140 })!, /above the highest/);
});
test('the changes are named for the confirmation, and a loud limit is flagged', () => {
  assert.deepEqual(rangeChanges(r, r), []); assert.deepEqual(rangeChanges(r, { ...r, volumeMax: 180 }), ['Highest volume (%): 200 to 180']);
  assert.equal(loud(r), false); assert.equal(loud({ ...r, headphonesMax: 160 }), true);
});
test('thirteen switches, the main one first, and every range field', () => { assert.equal(SWITCHES.length, 13); assert.equal(SWITCHES[0][0], 'clearSound'); assert.equal(FIELDS.length, 6); });
