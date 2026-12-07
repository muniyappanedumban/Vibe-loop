import { test } from 'node:test'; import assert from 'node:assert/strict'; import { applyHold } from '../src/lib/callHold';
const tr = () => ({ enabled: true });
test('a hold silences both ways; letting go keeps a muted microphone and a camera that was off as they were', () => {
  const mic = [tr()], cam = [tr()], theirs = [tr(), tr()]; const set = (held: boolean, muted = false, camOff = false) => applyHold({ held, muted, camOff }, { mic, cam }, theirs);
  const now = () => [mic[0].enabled, cam[0].enabled, theirs.every(t => t.enabled)];
  set(true); assert.deepEqual(now(), [false, false, false]);
  set(true, true, true); set(false, true, true); assert.deepEqual(now(), [false, false, true]);
  set(true); set(false); assert.deepEqual(now(), [true, true, true]);
});
