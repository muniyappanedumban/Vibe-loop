import test from 'node:test';
import assert from 'node:assert/strict';
import { lineStep, LOOK, lookOf, msLeft, overBy, secondsFor, SIZES, SPEEDS, step, wordsIn } from '../src/lib/prompter';
test('the pace is words a minute, at every letter size', () => {
  const text = Array(110).fill('word').join(' '); assert.equal(wordsIn(`  ${text}\n`), 110); assert.equal(secondsFor(text, 110), 60);
  assert.equal(msLeft({ text, speed: 110, height: 500, at: 0 }), 60000); assert.equal(msLeft({ text, speed: 110, height: 2000, at: 0 }), 60000);
  assert.equal(msLeft({ text, speed: 110, height: 500, at: 250 }), 30000);      // after a pause it goes on from where it was
  assert.equal(msLeft({ text, speed: 110, height: 500, at: 900 }), 0); assert.equal(msLeft({ text, speed: 110, height: 0, at: 0 }), 0);
  assert.equal(lineStep({ text, speed: 110, height: 400, line: 40 }), 6000);      // ten lines in a minute, one at a time
  assert.equal(overBy(text, 110, 15), 45); assert.equal(overBy(text, 110, 60), 0);
});
test('speed and size stay inside their lists; a damaged choice becomes the usual one', () => {
  assert.equal(step(SPEEDS, 80, -1), 80); assert.equal(step(SPEEDS, 80, 1), 110); assert.equal(step(SIZES, 42, 1), 42);
  assert.deepEqual(lookOf({ speed: 9999, size: 'x' }), LOOK); assert.deepEqual(lookOf(null), LOOK); assert.deepEqual(lookOf({ speed: 200, size: 18 }), { speed: 200, size: 18 });
});
