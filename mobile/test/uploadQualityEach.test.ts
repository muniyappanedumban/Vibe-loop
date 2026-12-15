// Choose the quality for each upload (switch uploadQualityEach OFF): only with the switch AND the person's own "Ask each time".
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answerQuality, askOnce, bothSay, photoQuality } from '../src/lib/qualityAsk';

const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('asks only when the admin switch and the person both say yes', () => {
  assert.equal(bothSay({ uploadQualityEach: true }, false), false); assert.equal(bothSay({}, true), false); assert.equal(bothSay({ uploadQualityEach: true }, true), true);
});
test('one question at a time: a choice comes back, a closed or replaced question gives nothing', async () => {
  const a = askOnce(), b = askOnce(); assert.equal(await a, null); answerQuality('original'); assert.equal(await b, 'original');
  const c = askOnce(); answerQuality(null); assert.equal(await c, null); answerQuality('720p');
});
test('the three sizes', () => assert.deepEqual((['720p', '1080p', 'original'] as const).map(photoQuality), [0.75, 0.9, 1]));
test('the picker asks before opening, a closed question picks nothing, and the app shows the question', () => {
  const s = read('../src/lib/media.ts');
  assert.ok(s.includes('await askQuality() : undefined; if (one === null) return [];') && s.includes('pickerQuality(one)') && read('../App.tsx').includes('<AskQuality />'));
});
