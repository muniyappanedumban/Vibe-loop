import test from 'node:test';
import assert from 'node:assert/strict';
import { arrange, move, toggle, PARTS } from '../src/lib/homeArrange';

test('no layout keeps today\'s order', () => {
  assert.deepEqual(arrange(null), { top: ['blinks', 'tabs'], later: ['hello', 'quick', 'stats', 'spark'] });
});
test('moving a part above the tabs puts it before the posts', () => {
  const l = move(null, 'hello', -1);
  assert.deepEqual(arrange(l).top, ['blinks', 'hello', 'tabs']);
});
test('hidden parts go; the tabs can never be hidden', () => {
  let l = toggle(null, 'spark'); l = toggle(l, 'tabs');
  const a = arrange(l);
  assert.ok(!a.later.includes('spark')); assert.ok(a.top.includes('tabs'));
});
test('an old saved order missing new parts still shows every part', () => {
  const a = arrange({ order: ['spark', 'tabs'], hidden: [] } as any);
  assert.equal(a.top.length + a.later.length, PARTS.length);
});
