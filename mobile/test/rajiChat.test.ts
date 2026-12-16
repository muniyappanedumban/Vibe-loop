import { test } from 'node:test';
import assert from 'node:assert/strict';
import { lastAsk, savedPair, tempTurns, type ChatLine } from '../src/lib/rajiChat.ts';
const u = (text: string): ChatLine => ({ from: 'user', text }), r = (text: string, source = 'server'): ChatLine => ({ from: 'rji', text, source });
test('the last question is found and only a saved pair is replaced', () => {
  assert.equal(lastAsk([]), -1); assert.equal(lastAsk([u('a'), r('b'), u('c')]), 2);
  assert.equal(savedPair([u('a'), r('b')]), true);
  assert.equal(savedPair([u('a')]), false);                 // stopped before the answer: nothing to replace
  assert.equal(savedPair([u('a'), r('b', 'phone')]), false); assert.equal(savedPair([u('a'), r('b', 'rules')]), false);
});
test('a temporary chat sends at most its last twelve lines', () => {
  const t = tempTurns(Array.from({ length: 20 }, (_, i) => u('x' + i))); assert.equal(t.length, 12); assert.equal(t[11].text, 'x19'); assert.deepEqual(Object.keys(t[0]), ['from', 'text']);
});
