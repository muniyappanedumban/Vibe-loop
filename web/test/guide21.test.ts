import test from 'node:test'; import assert from 'node:assert/strict';
import { GUIDE, clampStop, guideLabel, guideOn, namesStop } from '../src/guide21.ts';

test('the guide has 21 stops, in form order, ending at the review', () => {
  assert.equal(GUIDE.length, 21);
  assert.deepEqual(GUIDE.map(g => g.step), [...GUIDE.map(g => g.step)].sort());
  assert.equal(GUIDE[20].step, 3); assert.equal(new Set(GUIDE.map(g => g.title)).size, 21);
  assert.equal(guideLabel(0), 'Step 1 of 21: Brand');
});
test('OFF unless the switch is exactly true; stops stay in range', () => {
  assert.equal(guideOn({ 'adworks.guide21': true }), true); assert.equal(guideOn({ 'adworks.guide21': 'yes' }), false); assert.equal(guideOn(null), false);
  assert.equal(clampStop(-3), 0); assert.equal(clampStop(99), 20); assert.equal(clampStop(NaN), 0);
});
test('a stop finds its field by the words on the form', () => {
  assert.ok(namesStop('Total budget (₹) *', 'Total budget')); assert.ok(namesStop('Glow placements', 'placements'));
  assert.ok(namesStop('Landing page (optional)', 'Landing page')); assert.ok(!namesStop('Daily cap (₹, optional)', 'Total budget'));
});
