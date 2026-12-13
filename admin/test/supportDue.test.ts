import test from 'node:test';
import assert from 'node:assert/strict';
import { due, ruleLine, rulesProblem, type AgeRule, type Sla } from '../src/supportDue.ts';

const H = 3_600_000;
const s = (o: Partial<Sla>): Sla => ({ ackDueAt: 10 * H, ackAt: null, resolveDueAt: 100 * H, resolvedAt: null, ackOverdue: false, resolveOverdue: false, windowHours: 72, ...o });

test('the due line follows the next thing owed', () => {
  assert.deepEqual(due(s({}), 4 * H), { text: 'First answer due in 6 h', late: false });
  assert.deepEqual(due(s({}), 13 * H), { text: 'First answer late by 3 h', late: true });
  assert.deepEqual(due(s({ ackAt: 5 * H }), 40 * H), { text: 'Fix due in 3 days', late: false });
  assert.deepEqual(due(s({ ackAt: 5 * H }), 110 * H), { text: 'Fix late by 10 h', late: true });
  assert.equal(due(s({ resolvedAt: 50 * H }), 500 * H).text, 'Resolved in time');
  assert.equal(due(null, 1).text, '');
});

test('age rules read plainly and bad lists are refused before saving', () => {
  const r: AgeRule = { id: 'up', when: 'unanswered', afterHours: 4, do: 'raise', on: true };
  assert.equal(ruleLine(r), 'No staff answer yet for 4 h → raise the priority one step');
  assert.equal(rulesProblem([r]), null);
  assert.match(rulesProblem([r, r])!, /own short name/);
  assert.match(rulesProblem([{ ...r, afterHours: 0 }])!, /1 to 720/);
  assert.match(rulesProblem([{ ...r, do: 'close' }])!, /not possible/);
});
