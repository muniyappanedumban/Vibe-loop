import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EMPTY_MOVE, moveBody, moveForm } from '../src/myDay.ts';
test('a routine goes to the form and back unchanged; a broken line is named', () => {
  const m = { slug: 'x-1', title: 'A', level: 'easy' as const, seated: true, care: 'Ask a doctor first.', steps: [{ seconds: 45, name: 'Push', how: 'a | b' }], checkedBy: null, published: false };
  const b = moveBody(moveForm(m as any)); assert.deepEqual(b, { title: 'A', level: 'easy', seated: true, care: m.care, steps: m.steps });
  assert.match(String(moveBody({ ...EMPTY_MOVE, steps: '45 | A | b\n5 | B | c' })), /^Step 2/); assert.equal(moveBody(EMPTY_MOVE), 'Write at least one step.');
});
