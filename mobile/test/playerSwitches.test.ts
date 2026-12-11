// R184 item 3: the released player keys default ON when missing (before the config loads, or from an older server); playerCaptions is new and OFF.
import test from 'node:test';
import assert from 'node:assert/strict';
import { switchesFrom } from '../src/lib/playerSwitchesModel.ts';

test('an empty or missing config keeps today\'s behaviour: speed chip, autoplay and sound on; captions off', () => {
  for (const f of [undefined, null, {}]) {
    assert.deepEqual(switchesFrom(f), { speedChip: true, autoplay: true, soundOnDefault: true, captions: false });
  }
});

test('the released keys can be turned off, and captions turn on only when true', () => {
  const off = switchesFrom({ playerSpeedChip: false, playerAutoplay: false, playerSoundOn: false, playerCaptions: true });
  assert.deepEqual(off, { speedChip: false, autoplay: false, soundOnDefault: false, captions: true });
  assert.equal(switchesFrom({ playerCaptions: 'yes' as any }).captions, false);      // not a real true: stays OFF
});
