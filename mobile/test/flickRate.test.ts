// Flick speed (owner, 7 Dec, vibeloop1's decision): the chip shows the speed the video really plays at (a 0.5× post shows 0.5×),
// a viewer's pick overrides the post's speed (1× is a true 1×), and the Create editor says plainly when a post is slowed.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CHIP_RATES, nextChipRate, playRate, rateLabel } from '../src/lib/flickRate.ts';

const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('a post with no pick plays at its own speed; a 0.5x post plays and shows 0.5x', () => {
  assert.equal(playRate(null, 0.5), 0.5);
  assert.equal(rateLabel(playRate(null, 0.5)), '0.5×');
  assert.equal(playRate(null, undefined), 1);
  assert.equal(playRate(null, 0), 1, 'a bad creator speed falls back to 1x');
});

test('a viewer pick overrides the post, and picking 1x plays at a true 1x', () => {
  assert.equal(playRate(1, 0.5), 1, 'picked 1x on a slowed post plays at 1x');
  assert.equal(playRate(2, 0.5), 2);
  assert.equal(rateLabel(playRate(1, 0.5)), '1×');
});

test('the chip cycles 1 → 1.5 → 2 → 0.5 → 1 from the speed on screen', () => {
  assert.deepEqual(CHIP_RATES, [1, 1.5, 2, 0.5]);
  assert.equal(nextChipRate(1), 1.5);
  assert.equal(nextChipRate(0.5), 1);
  assert.equal(nextChipRate(0.75), 1, 'a speed not on the chip starts the cycle at 1x');
});

test('FlickParts plays the one effective speed and shows it on the chip (source checks)', () => {
  const fp = src('src/components/FlickParts.tsx');
  assert.match(fp, /const effective = playRate\(/);
  assert.match(fp, /player\.playbackRate = effective/);
  assert.match(fp, /rateLabel\(effective\)/);
  assert.doesNotMatch(fp, /baseSpeed \* /, 'no more multiplying the post speed by the chip');
});

test('the sheet follows the post until a pick, and the Create editor names a slowed post', () => {
  assert.match(src('src/components/FlickMore.tsx'), /create<\{ rate: number \| null/);
  assert.match(src('src/screens/Studio.tsx'), /This post plays at \$\{vEdit\.speed\}×/);
});
