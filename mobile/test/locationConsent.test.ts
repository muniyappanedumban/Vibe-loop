import { test } from 'node:test';
import assert from 'node:assert/strict';
import { shouldAsk, pointFor, LOCATION_NOTICE } from '../src/lib/locationConsent.ts';
const day = 86_400_000, now = Date.UTC(2026, 11, 3);
test('asks only when on, undecided, and not "Not now" in the last 30 days', () => {
  assert.equal(shouldAsk(false, { choice: null }, null, now), false);
  assert.equal(shouldAsk(true, null, null, now), false);
  assert.equal(shouldAsk(true, { choice: 'none' }, null, now), false);
  assert.equal(shouldAsk(true, { choice: 'approx' }, null, now), false);
  assert.equal(shouldAsk(true, { choice: null }, null, now), true);
  assert.equal(shouldAsk(true, { choice: null }, now - 29 * day, now), false);
  assert.equal(shouldAsk(true, { choice: null }, now - 31 * day, now), true);
});
test('nothing is sent without a yes; approximate is about 1 km; precise needs both the choice and the phone', () => {
  assert.equal(pointFor(null, 12.12345, 78.16789, 8, true), null); assert.equal(pointFor('none', 12.1, 78.1, 8, true), null);
  assert.deepEqual(pointFor('approx', 12.12345, 78.16789, 8, true), { lat: 12.12, lng: 78.17, accuracyM: 1000 });
  assert.deepEqual(pointFor('precise', 12.12345, 78.16789, 8.4, true), { lat: 12.12345, lng: 78.16789, accuracyM: 8 });
  assert.deepEqual(pointFor('precise', 12.12345, 78.16789, 8, false), { lat: 12.12, lng: 78.17, accuracyM: 1000 });
  assert.equal(pointFor('approx', NaN, 1, 1, true), null); assert.equal(pointFor('approx', 91, 1, 1, true), null);
});
test('the notice says what, how exact, how to turn it off, and never in Hush', () => { for (const w of [/about 1 km/, /exact spot/, /turn it off/, /never use it in Hush/]) assert.match(LOCATION_NOTICE, w); });
