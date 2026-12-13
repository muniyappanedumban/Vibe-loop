import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fxChoices, nextFx } from '../src/chat/callFxCore';

const web = { web: true, segmentation: true, webgl: true, capture: true };
test('nothing is offered while both switches are OFF, or on a phone', () => {
  assert.deepEqual(fxChoices({ blur: false, beauty: false }, web), []);
  assert.deepEqual(fxChoices({ blur: true, beauty: true }, { ...web, web: false }), []);
  assert.deepEqual(fxChoices({ blur: true, beauty: true }, { ...web, capture: false }), []);
});
test('each switch adds only its own choices, and only what the browser can do', () => {
  assert.deepEqual(fxChoices({ blur: true, beauty: false }, web).map(c => c.key), ['none', 'blur']);
  assert.deepEqual(fxChoices({ blur: true, beauty: false }, { ...web, segmentation: false }), []);
  assert.deepEqual(fxChoices({ blur: false, beauty: true }, web).map(c => c.key), ['none', 'smooth', 'portrait', 'facelight']);
});
test('the one button walks the choices and comes back to none', () => {
  const c = fxChoices({ blur: true, beauty: true }, web); let f: any = 'none'; const seen = [];
  for (let i = 0; i < c.length; i++) { f = nextFx(f, c); seen.push(f); }
  assert.deepEqual(seen, ['blur', 'smooth', 'portrait', 'facelight', 'none']); assert.equal(nextFx('blur', []), 'none');
});
test('the call uses the photo shaders and swaps the sent track, never adds one', () => {
  const src = readFileSync(new URL('../src/chat/callFx.ts', import.meta.url), 'utf8');
  assert.match(src, /from '\.\.\/lib\/beautyCore'/); assert.match(src, /replaceTrack/); assert.doesNotMatch(src, /addTrack/);
  const ui = readFileSync(new URL('../src/chat/screens/Parity.tsx', import.meta.url), 'utf8');
  assert.match(ui, /callBackground1to1 === true/); assert.match(ui, /callBeauty === true/);
});
