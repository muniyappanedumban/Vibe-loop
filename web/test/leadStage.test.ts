// R113 batch 4: lead stages (vibeloop5 23d605a16).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canSetStage, hasStages, stageError, stageOf, STAGES } from '../src/leadStage.ts';

test('four server stages, new by default', () => { assert.deepEqual([...STAGES], ['new', 'contacted', 'won', 'lost']); assert.equal(stageOf({}), 'new'); assert.equal(stageOf({ stage: 'won' }), 'won'); assert.equal(stageOf({ stage: 'x' }), 'new'); });
test('older server without stages: no stage column', () => { assert.equal(hasStages([{}, {}]), false); assert.equal(hasStages([{ stage: 'new' }]), true); });
test('owner only: org owner or a single-owner account (no /org); members and unknown read-only', () => {
  assert.equal(canSetStage({ myRole: 'owner' }), true); assert.equal(canSetStage('none'), true);
  assert.equal(canSetStage({ myRole: 'admin' }), false); assert.equal(canSetStage({ myRole: 'member' }), false); assert.equal(canSetStage(null), false);
});
test('403 / 404 / 422 each have their own message', () => {
  const m = [403, 404, 422, 500].map(stageError); assert.equal(new Set(m).size, 4); assert.match(m[0], /owner/); assert.match(m[2], /New, Contacted, Won or Lost/);
});
