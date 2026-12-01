import { test } from 'node:test';
import assert from 'node:assert/strict';
import { placeTargets } from '../src/placeTargets.ts';
import { clampKm, inIndia, radiusOn } from '../src/placeTargets.ts';
const S = [{ code: 'TN', name: 'Tamil Nadu' }, { code: 'KA', name: 'Karnataka' }, { code: 'WB', name: 'West Bengal' }, { code: 'DL', name: 'Delhi' }, { code: 'ND', name: 'New Delhi' }];
test('PIN and state from an address', () => {
  assert.deepEqual(placeTargets('Brigade Rd, Bengaluru, Karnataka 560025, India', S), { pin: '560025', state: S[1] });
  assert.deepEqual(placeTargets('Salem, Tamil Nadu', S), { pin: null, state: S[0] });
});
test('no false PINs (phone numbers, 7 digits, a leading 0) and the longest state name wins', () => {
  assert.equal(placeTargets('Call 98765432 Kolkata, West Bengal 7000123', S).pin, null);
  assert.equal(placeTargets('Office 012345, Delhi', S).pin, null);
  assert.equal(placeTargets('Connaught Place, New Delhi 110001', S).state?.code, 'ND');
});
test('nothing found: both null', () => { assert.deepEqual(placeTargets('Somewhere', S), { pin: null, state: null }); });

test('radius and map areas show only when VibeLoop switched them on (OFF by default)', () => {
  assert.equal(radiusOn(undefined), false); assert.equal(radiusOn({}), false); assert.equal(radiusOn({ enabled: 'true' }), false); assert.equal(radiusOn({ enabled: true }), true);
});
test('a picked place starts inside the admin km limits; corners must be in India', () => {
  assert.equal(clampKm(10, 15, 50), 15); assert.equal(clampKm(10, 1, 5), 5); assert.equal(clampKm(10, 1, 100), 10);
  assert.ok(inIndia(12.97, 77.6)); assert.ok(!inIndia(77.6, 12.97)); assert.ok(!inIndia(51.5, -0.12));
});
