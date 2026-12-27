import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { halves, twoSided, widths } from '../src/lib/twoSides.ts';

test('two halves only for a plain question with two answers', () => {
  const o = [{ text: 'Tea' }, { text: 'Coffee' }];
  assert.equal(twoSided({ options: o }), true); assert.equal(twoSided({ options: [...o, { text: 'Milk' }] }), false);
  assert.equal(twoSided({ options: o, quiz: { right: 1 } }), false); assert.equal(twoSided({ options: [{ text: 'Tea', pic: '/a.jpg' }, o[1]] }), false); assert.equal(twoSided(null), false);
});
test('the numbers add up to 100 and the narrow side keeps room', () => {
  assert.deepEqual(halves(0, 0), [50, 50]); assert.deepEqual(halves(1, 2), [33, 67]); assert.deepEqual(widths(halves(0, 9)), [30, 70]); assert.deepEqual(widths(halves(9, 0)), [70, 30]);
});
test('chat and Glow keep their own rows for every other poll', () => {
  for (const f of ['chat/screens/Chats.tsx', 'screens/Social.tsx']) { const s = readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'); assert.match(s, /<TwoSides poll=[\s\S]{0,2200}<\/TwoSides>\s*<QuizSays/, f); }
});
