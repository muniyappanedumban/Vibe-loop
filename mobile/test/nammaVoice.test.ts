import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nammaPath, nammaOn, nammaFits, nammaLangs } from '../src/lib/nammaVoice';

test('path clamps the page size and keeps the cursor', () => {
  assert.equal(nammaPath('ta'), '/namma-voice?lang=ta&limit=20');
  assert.equal(nammaPath('hi', 'c1', 99), '/namma-voice?lang=hi&limit=50&before=c1');
});
test('on only when both switches are exactly true', () => {
  assert.equal(nammaOn({ nammaVoice: true, audioPosts: true }), true);
  assert.equal(nammaOn({ nammaVoice: true, audioPosts: false }), false);
  assert.equal(nammaOn({ nammaVoice: 'true', audioPosts: true }), false);
  assert.equal(nammaOn(null), false);
});
test('length fits the limit', () => {
  assert.equal(nammaFits(60, 60), true); assert.equal(nammaFits(61, 60), false); assert.equal(nammaFits(0, 60), false);
  assert.ok(nammaLangs(['ta']).length === 1);
});
