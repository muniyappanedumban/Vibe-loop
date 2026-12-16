import { test } from 'node:test';
import assert from 'node:assert/strict';
import { choiceOf, withChoice } from '../src/callSwitches.ts';

test('R132 screen 54: one call switch changes, the rest of the layer stays', () => {
  const l = { theme: 'x', features: { calls: false, push: true } };
  assert.deepEqual([choiceOf(l, 'calls'), choiceOf(l, 'push'), choiceOf(l, 'groupCalls'), choiceOf(undefined, 'calls')], ['off', 'on', 'same', 'same']);
  assert.deepEqual(withChoice(l, 'calls', 'same'), { theme: 'x', features: { push: true } });
  assert.deepEqual(withChoice(undefined, 'calls', 'off'), { features: { calls: false } });
  assert.equal(withChoice({ features: { calls: true } }, 'calls', 'same'), null);
  assert.deepEqual(l.features, { calls: false, push: true });
});
import { emojiOf } from '../src/callSwitches.ts';
test('typed emoji: split, each once, eight at most', () => { assert.deepEqual(emojiOf(' 👍 👏,👍 '), ['👍', '👏']); assert.equal(emojiOf('1 2 3 4 5 6 7 8 9').length, 8); });
import { CALLS, sumProblem } from '../src/callSwitches.ts';
test('call parts are listed once; summary rules are checked before saving', () => { assert.equal(new Set(CALLS.map(c => c[0])).size, CALLS.length);
  assert.equal(sumProblem({ ways: [], keepDays: 90, linkDays: 7 }), null); assert.match(sumProblem({ ways: [], keepDays: 0, linkDays: 7 })!, /365/); assert.match(sumProblem({ ways: [], keepDays: 9, linkDays: 31 })!, /30/); });
