import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SWITCHES, limitChanges, limitsError } from '../src/mediaPlayer.ts';
test('limits are checked and changes are named; the main switches come first', () => {
  const l = { maxHeight: 1080, resumeDays: 90 }; assert.equal(limitsError(l), null); assert.ok(limitsError({ ...l, maxHeight: 999 })); assert.ok(limitsError({ ...l, resumeDays: NaN })); assert.ok(limitsError({ ...l, resumeDays: 400 }));
  assert.deepEqual(limitChanges(l, l), []); assert.deepEqual(limitChanges(l, { maxHeight: 720, resumeDays: 90 }), ['Highest picture: 1080 to 720']); assert.deepEqual(SWITCHES.slice(0, 2).map(s => s[0]), ['inAppPlayer', 'playerEverywhere']);
});

test('Videos: seconds before the buttons go', () => {
  const l = { maxHeight: 1080, resumeDays: 90, hideSec: 2 }; assert.equal(limitsError(l), null); for (const hideSec of [0, 11, 1.5, NaN]) assert.ok(limitsError({ ...l, hideSec }));
  assert.deepEqual(limitChanges(l, { ...l, hideSec: 4 }), ['Seconds before the buttons go: 2 to 4']); assert.deepEqual(limitChanges({ maxHeight: 1080, resumeDays: 90 }, l), []);
});
