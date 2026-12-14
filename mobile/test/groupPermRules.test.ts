import { test } from 'node:test';
import assert from 'node:assert/strict';
import { toggled, ruleWords } from '../src/chat/groupPermRules.ts';

test('picking a person twice takes them back', () => { assert.deepEqual(toggled(['a'], 'b'), ['a', 'b']); assert.deepEqual(toggled(['a', 'b'], 'a'), ['b']); });
test('people are picked only where the Hood picks people, and never its admins', () => {
  const p = { on: true, post: 'chosen', invite: 'admins', picked: {} } as const;
  assert.deepEqual(ruleWords(p, 'member'), ['post']); assert.deepEqual(ruleWords(p, 'moderator'), ['post']);
  assert.deepEqual(ruleWords(p, 'admin'), []); assert.deepEqual(ruleWords({ ...p, on: false }, 'member'), []); assert.deepEqual(ruleWords({ ...p, picked: undefined }, 'member'), []); assert.deepEqual(ruleWords(null, 'member'), []);
});
