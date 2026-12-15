import test from 'node:test';
import assert from 'node:assert/strict';
import { clock, partyPos } from '../src/lib/partyClock';
test('a playing party moves on with time, a paused one stays', () => {
  assert.equal(partyPos({ pos: 10, playing: true, at: 1000 }, 6000), 15); assert.equal(partyPos({ pos: 10, playing: false, at: 1000 }, 6000), 10);
  assert.equal(partyPos({ pos: 10, playing: true, at: 1000 }, 60_000, 20), 20); assert.equal(partyPos({ pos: 10, playing: true, at: 9000 }, 6000), 10);
});
test('the clock reads like a video clock', () => { assert.equal(clock(5), '0:05'); assert.equal(clock(760), '12:40'); assert.equal(clock(3725), '1:02:05'); });
