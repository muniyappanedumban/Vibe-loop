import { test } from 'node:test';
import assert from 'node:assert/strict';
import { outOfSight, whyWaiting, worthShowing } from '../src/pressFeedback.ts';

test('answers are repeated, loading lines are not', () => {
  assert.equal(worthShowing('No lipSync engine is installed'), true); assert.equal(worthShowing('Saved'), true);
  for (const t of ['', ' ', 'Loading…', 'Saving…', 'Loading your permissions…']) assert.equal(worthShowing(t), false, t);
});
test('only a line outside the screen is repeated', () => {
  assert.equal(outOfSight({ top: -200, bottom: -180 }, 800), true); assert.equal(outOfSight({ top: 900, bottom: 920 }, 800), true);
  assert.equal(outOfSight({ top: 20, bottom: 40 }, 800, 76), true); assert.equal(outOfSight({ top: 300, bottom: 320 }, 800, 76), false);
});
test('a greyed-out button says why, its own words first', () => {
  assert.equal(whyWaiting('Enable', 'Reference only'), 'Reference only'); assert.match(whyWaiting('Review and save', ''), /Nothing to save/); assert.match(whyWaiting('Add', ''), /Fill in/);
});
