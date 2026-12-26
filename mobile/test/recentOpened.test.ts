import test from 'node:test';
import assert from 'node:assert/strict';
import { pushOpened, titleFor, nice } from '../src/lib/recentOpened';

test('newest first, one row per place, at most 8', () => {
  let l: any[] = [];
  l = pushOpened(l, 'Chat', { id: 'c1', title: 'Priya' }, 1);
  l = pushOpened(l, 'LoopDetail', { id: 'l1', name: 'Chennai Runners' }, 2);
  l = pushOpened(l, 'Chat', { id: 'c1', title: 'Priya' }, 3);
  assert.deepEqual(l.map(r => r.title), ['Priya', 'Chennai Runners']);
  for (let i = 0; i < 20; i++) l = pushOpened(l, 'Shop', { id: 's' + i }, 10 + i);
  assert.equal(l.length, 8);
});
test('tabs and passing screens are skipped', () => {
  const l: any[] = [];
  assert.equal(pushOpened(l, 'Home', undefined, 1), l);
  assert.equal(pushOpened(l, 'Search', undefined, 1), l);
});
test('titles read plainly', () => {
  assert.equal(nice('MoneyBook'), 'Money book');
  assert.equal(titleFor('Profile', { handle: 'asha' }), '@asha');
});
test('a screen opened with a whole object is not kept (it could not open again)', () => {
  const l: any[] = [];
  assert.equal(pushOpened(l, 'PostDetail', { post: { id: 'p1' } }, 1), l);
  assert.equal(pushOpened(l, 'PostDetail', { id: 'p1' }, 1).length, 1);
});
