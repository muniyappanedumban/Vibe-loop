import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sortSessions, deviceName, endsHere, type Ses } from '../src/sessions.ts';
const s = (id: string, lastSeen: number | null, current = false, device: string | null = 'Pixel 8'): Ses => ({ id, device, ip: null, createdAt: 1, lastSeen, current });

test('this device first, then the most recently used', () => {
  assert.deepEqual(sortSessions([s('a', 10), s('b', 30), s('me', 5, true), s('c', null)]).map(x => x.id), ['me', 'b', 'a', 'c']);
});
test('a blank device name reads Unknown device', () => {
  assert.equal(deviceName(s('a', 1, false, '  ')), 'Unknown device'); assert.equal(deviceName(s('a', 1, false, null)), 'Unknown device'); assert.equal(deviceName(s('a', 1)), 'Pixel 8');
});
test('revoking this browser signs it out here too', () => {
  assert.equal(endsHere({ signedOutSelf: true }, s('a', 1)), true); assert.equal(endsHere({}, s('me', 1, true)), true); assert.equal(endsHere({ signedOutSelf: false }, s('a', 1)), false);
});
