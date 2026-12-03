import { test } from 'node:test';
import assert from 'node:assert/strict';
import { decisionBody, decisionProblem, isStale, questionLines, type HeldForm } from '../src/leadReview.ts';

const f: HeldForm = { id: 'f1', name: 'Test drive', seen: 3, at: 1, owner: { id: 'u', handle: 'shop' },
  questions: [{ label: 'Car', type: 'choice', options: ['A', 'B'], required: true }, { label: 'Notes' }] };

test('lead review: a refusal needs a reason; the read version always goes with the decision', () => {
  assert.equal(decisionProblem('approve', ''), null);
  assert.equal(decisionProblem('refuse', '  '), 'Tell the owner why');
  assert.notEqual(decisionProblem('refuse', 'x'.repeat(301)), null);
  assert.deepEqual(decisionBody(f, 'approve', 'ignored'), { action: 'approve', reason: '', seen: 3 });
  assert.deepEqual(decisionBody(f, 'refuse', ' Misleading offer '), { action: 'refuse', reason: 'Misleading offer', seen: 3 });
  assert.ok(isStale(409) && !isStale(400));
});

test('lead review: every question is shown as plain text', () => {
  assert.deepEqual(questionLines(f), ['Car * · choice (A / B)', 'Notes · text']);
});
