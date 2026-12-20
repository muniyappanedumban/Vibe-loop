import { test } from 'node:test'; import assert from 'node:assert/strict';
import { claimSound, releaseSound, soundOwner } from '../src/lib/soundOwner';
test('one player heard at a time: a new one pauses the last; releasing leaves nobody', () => {
  let a = 0, b = 0; const A = { stop: () => { a++; } }, B = { stop: () => { b++; } };
  claimSound(A); assert.equal(soundOwner(), A); claimSound(A); assert.equal(a, 0);   // the same one again: no pause
  claimSound(B); assert.equal(a, 1); assert.equal(soundOwner(), B);
  releaseSound(A); assert.equal(soundOwner(), B);   // not the owner: nothing changes
  releaseSound(B); assert.equal(soundOwner(), null); assert.equal(b, 0);
});
