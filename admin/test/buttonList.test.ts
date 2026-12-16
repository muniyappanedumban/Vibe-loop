import test from 'node:test'; import assert from 'node:assert/strict';
import { isOff, pick, plainPart, setButton, type Listed } from '../src/buttonList.ts';
test('off, back on, and a layer that puts back what is off above it', () => {
  const off = setButton(undefined, undefined, 'Home', 'Ask', false); assert.deepEqual(off, { Home: { Ask: false } }); assert.equal(isOff(off, undefined, 'Home', 'Ask'), true);
  assert.equal(setButton(off, undefined, 'Home', 'Ask', true), undefined);
  const back = setButton(undefined, off, 'Home', 'Ask', true); assert.deepEqual(back, { Home: { Ask: true } }); assert.equal(isOff(back, off, 'Home', 'Ask'), false); assert.equal(isOff(undefined, off, 'Home', 'Ask'), true);
});
test('found by page or by words, or only what is off', () => {
  const L: Listed[] = [{ screen: '*', part: 'PostCard', essential: false, buttons: [{ words: 'Share', must: false }, { words: 'Report', must: true }] }, { screen: 'Home', part: 'Home', essential: false, buttons: [{ words: 'Ask', must: false }] }];
  assert.equal(plainPart('PostCard'), 'Post Card'); assert.deepEqual(pick(L, 'post card', () => false, false).map(p => p.buttons.length), [2]);
  assert.deepEqual(pick(L, '', (_s, w) => w === 'Share', true).flatMap(p => p.buttons.map(b => b.words)), ['Share']);
});
