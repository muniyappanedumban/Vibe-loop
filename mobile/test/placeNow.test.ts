import { test } from 'node:test';
import assert from 'node:assert/strict';
import { placeNow } from '../src/lib/placeNow.ts';
const never = () => new Promise<never>(() => {}); const at = (latitude: number) => ({ coords: { latitude, longitude: 80 } });
test('a place and its name', async () => assert.deepEqual(await placeNow({ getCurrentPositionAsync: async () => at(13), getLastKnownPositionAsync: async () => null, reverseGeocodeAsync: async () => [{ district: 'Adyar', city: 'Chennai' }] }), { lat: 13, lng: 80, name: 'Adyar, Chennai' }));
test('the name never answers: the place still goes', async () => assert.deepEqual(await placeNow({ getCurrentPositionAsync: async () => at(13), getLastKnownPositionAsync: async () => null, reverseGeocodeAsync: never }, 20, 20), { lat: 13, lng: 80, name: '' }));
test('no new position in time: the last recent one; none: null, never an endless wait', async () => {
  assert.equal((await placeNow({ getCurrentPositionAsync: never, getLastKnownPositionAsync: async () => at(12), reverseGeocodeAsync: async () => [] }, 20, 20))?.lat, 12);
  assert.equal(await placeNow({ getCurrentPositionAsync: async () => { throw new Error('off'); }, getLastKnownPositionAsync: async () => null, reverseGeocodeAsync: never }, 20, 20), null);
});
