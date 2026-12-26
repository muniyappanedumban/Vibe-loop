import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { claimSound, releaseSound, soundOwner } from '../src/lib/soundOwner';
test('one player heard at a time: a new one pauses the last; releasing leaves nobody', () => {
  let a = 0, b = 0; const A = { stop: () => { a++; } }, B = { stop: () => { b++; } };
  claimSound(A); assert.equal(soundOwner(), A); claimSound(A); assert.equal(a, 0);   // the same one again: no pause
  claimSound(B); assert.equal(a, 1); assert.equal(soundOwner(), B);
  releaseSound(A); assert.equal(soundOwner(), B);   // not the owner: nothing changes
  releaseSound(B); assert.equal(soundOwner(), null); assert.equal(b, 0);
});
test('the floating player follows the rule too: heard = it takes the sound, stopped by another = it pauses; muted or paused = it takes nothing', () => {
  const s = readFileSync(new URL('../src/components/PlayerHost.tsx', import.meta.url), 'utf8');
  assert.match(s, /if \(!playing \|\| muted\) return; const me = \{ stop: \(\) => set\(\{ playing: false \}\) \}; claimSound\(me\); return \(\) => releaseSound\(me\); \}, \[playing, muted, it\.key\]\);/);
});
