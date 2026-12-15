// Choose the quality for each upload (lib/uploadQuality.ts, switch uploadQualityEach OFF): only with the switch AND the person's own "Ask each time".
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answerQuality, askEachOn, askQuality, pickerQuality, useUploadQuality } from '../src/lib/uploadQuality';

test('asks only when the admin switch and the person both say yes', () => {
  useUploadQuality.setState({ each: false }); assert.equal(askEachOn({ uploadQualityEach: true }), false);
  useUploadQuality.setState({ each: true }); assert.equal(askEachOn({}), false); assert.equal(askEachOn({ uploadQualityEach: true }), true);
});
test('the choice for one upload wins over the usual one, and the usual one is kept', () => {
  useUploadQuality.setState({ q: '720p' }); assert.equal(pickerQuality('original').quality, 1); assert.equal(pickerQuality().quality, 0.75); assert.equal(useUploadQuality.getState().q, '720p');
});
test('the picker asks before opening and a closed question picks nothing', () => {
  const s = readFileSync(new URL('../src/lib/media.ts', import.meta.url), 'utf8');
  assert.ok(s.includes('await askQuality() : undefined; if (one === null) return [];') && s.includes('pickerQuality(one)'));
});
test('one question at a time: a choice comes back, a closed or replaced question gives nothing', async () => {
  const a = askQuality(); const b = askQuality(); assert.equal(await a, null); answerQuality('original'); assert.equal(await b, 'original');
  const c = askQuality(); answerQuality(null); assert.equal(await c, null); answerQuality('720p');
});
