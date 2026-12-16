import test from 'node:test';
import assert from 'node:assert/strict';
import { closed, daysLeft, share, toolName } from '../src/lib/special.ts';
test('days left are said only near the end of something that runs', () => {
  const now = 1_000_000_000_000, day = 86_400_000;
  assert.equal(daysLeft({ state: 'on', end: now + 3.2 * day }, now), 4); assert.equal(daysLeft({ state: 'on', end: now + 30 * day }, now), null); assert.equal(daysLeft({ state: 'ended', end: now - day }, now), null);
});
test('the goal never goes over full, and no goal is nothing', () => {
  const m = { month: '2026-12', orders: 12, amount: 0, campaigns: 1, reached: true }; assert.equal(share({ ...m, goal: { what: 'orders', n: 10 } }), 1); assert.equal(share({ ...m, goal: { what: 'campaigns', n: 4 } }), 0.25); assert.equal(share({ ...m, goal: null }), 0); assert.equal(share(undefined), 0);
});
test('names are words, also for a tool nobody named yet', () => { assert.equal(toolName('priority_support'), 'Help comes first'); assert.equal(toolName('new_thing'), 'New thing'); assert.equal(closed('left'), true); assert.equal(closed('paused'), false); });
