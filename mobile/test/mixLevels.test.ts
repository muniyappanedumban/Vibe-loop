import test from 'node:test';
import assert from 'node:assert/strict';
import { LEVELS, levelAt, mixBody, readLevels } from '../src/lib/mixLevels';
import { fromBody, toBody } from '../src/lib/studioProject';

test('each sound is sent with its own volume, the fade only when it was chosen', () => {
  assert.equal(mixBody(LEVELS, true, null, null), null);
  assert.deepEqual(mixBody({ clips: 30, music: 80, voice: 60, fade: true }, true, 's1', '/media/v.m4a'), { music: { soundId: 's1', volume: 0.8, fadeSec: 2 }, voiceOver: { mediaUrl: '/media/v.m4a', volume: 0.6 }, keepOriginal: true, duck: true, originalVolume: 0.3 });
  assert.ok(!('fadeSec' in (mixBody(LEVELS, true, 's1', null) as any).music));
});
test('a finger on the bar, and a damaged saved value', () => {
  assert.deepEqual([levelAt(-9, 200, 5), levelAt(101, 200, 0), levelAt(999, 200, 0)], [5, 50, 100]);
  assert.deepEqual(readLevels({ clips: 'x', music: 0, voice: 900, fade: 1 }), { clips: 100, music: 5, voice: 100, fade: false });
});
test('the volumes are saved with the project', () => {
  const e = { clips: [], speed: 1, keepOrig: true, voice: null, music: null, levels: { clips: 0, music: 70, voice: 100, fade: true } };
  assert.deepEqual(fromBody(JSON.parse(JSON.stringify(toBody('a', e)))).levels, e.levels);
});
