import { test } from 'node:test';
import assert from 'node:assert/strict';
import { removeOption, lessonProblem, roleBoxes } from '../src/academyForm.ts';

test('removing an option keeps the right answer on the same text (vibeloop3 MED)', () => {
  const q = { q: 'Pick', options: ['A', 'B', 'C'], answer: 1 };              // B is right
  const a = removeOption(q, 0); assert.deepEqual(a.options, ['B', 'C']); assert.equal(a.options[a.answer!], 'B');
  const c = removeOption(q, 2); assert.equal(c.options[c.answer!], 'B');
  const b = removeOption(q, 1); assert.equal(b.answer, -1);                      // the right one removed: pick again
  assert.match(lessonProblem('Title', 'Some lesson text', [b])!, /Pick the right option/);
  assert.equal(lessonProblem('Title', 'Some lesson text', [a]), null);
});

test('a role no longer in the staff list still has a box', () => {
  assert.deepEqual(roleBoxes(['owner', 'support'], ['support', 'old_role']), ['owner', 'support', 'old_role']);
});
