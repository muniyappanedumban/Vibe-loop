import test from 'node:test';
import assert from 'node:assert/strict';
import { levelName, nextLevel, nothing, percent } from '../src/lib/creatorRewards';
test('a bar is full only when the goal is reached', () => { assert.equal(percent(999, 1000), 99); assert.equal(percent(1000, 1000), 100); assert.equal(percent(0, 10), 0); });
test('the next level is the first one with a number missing', () => {
  const items = [{ id: 'a', name: 'First', paise: 0, views: 10, watch: 0 }, { id: 'b', name: 'Second', paise: 0, views: 10, watch: 5 }];
  assert.equal(nextLevel({ now: '', month: { views: 10, watch: 1 }, items })?.id, 'b'); assert.equal(nextLevel({ now: 'b', month: { views: 10, watch: 5 }, items }), null); assert.equal(levelName({ now: 'b', month: { views: 0, watch: 0 }, items }), 'Second'); assert.equal(levelName({ now: 'gone', month: { views: 0, watch: 0 }, items }), null);
});
test('an empty plan says so', () => { assert.equal(nothing({ on: true, got: [], levels: { now: '', month: { views: 0, watch: 0 }, items: [] }, milestones: [], seasons: null }), true); });
