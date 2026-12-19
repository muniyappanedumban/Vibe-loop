import test from 'node:test';
import assert from 'node:assert/strict';
import { clock, partyPos } from '../src/lib/partyClock';
test('a playing party moves on with time, a paused one stays', () => {
  assert.equal(partyPos({ pos: 10, playing: true, at: 1000 }, 6000), 15); assert.equal(partyPos({ pos: 10, playing: false, at: 1000 }, 6000), 10);
  assert.equal(partyPos({ pos: 10, playing: true, at: 1000 }, 60_000, 20), 20); assert.equal(partyPos({ pos: 10, playing: true, at: 9000 }, 6000), 10);
});
test('the clock reads like a video clock', () => { assert.equal(clock(5), '0:05'); assert.equal(clock(760), '12:40'); assert.equal(clock(3725), '1:02:05'); });

test('Party: the touches are those of Videos, and only who may steer pauses it for everyone', async () => {
  const { partyTouch: t } = await import('../src/lib/partyClock'); const on = { twice: false, playing: true, steer: true, hides: true, tapPause: true };
  assert.equal(t(on), 'bars'); assert.equal(t({ ...on, twice: true }), 'flip'); assert.equal(t({ ...on, playing: false }), 'flip');
  for (const playing of [true, false]) { assert.equal(t({ ...on, steer: false, playing }), 'bars'); assert.equal(t({ ...on, steer: false, playing, twice: true }), 'heart'); }
  const off = { ...on, hides: false, tapPause: false }; assert.equal(t(off), null); assert.equal(t({ ...off, playing: false }), null); assert.equal(t({ ...off, twice: true }), 'heart');      // switches off: as before
});
