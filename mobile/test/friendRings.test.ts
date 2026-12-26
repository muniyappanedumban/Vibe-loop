import test from 'node:test'; import assert from 'node:assert/strict'; import { dayNo, halves, rings } from '../src/chat/ringRules.ts';
const NOW = Date.UTC(2026, 11, 26, 12), D = dayNo(NOW), one = (id: string, last: any = null, o = {}) => ({ id: 'cv_' + id, group: false, members: [{ id }], last, ...o });
test('each half is what that person did today', () => {
  assert.deepEqual(halves({ id: 'a', wrote: [D, D - 1] }, null, NOW), { me: true, them: false }); assert.deepEqual(halves({ id: 'a', wrote: [D, D] }, null, NOW), { me: true, them: true });
  assert.deepEqual(halves({ id: 'a', wrote: [D, D] }, null, NOW + 86_400_000), { me: false, them: false }, 'a new day opens it');
  assert.deepEqual(halves({ id: 'a', wrote: [null, null] }, one('a', { from: 'me', at: NOW }), NOW), { me: true, them: false }); assert.deepEqual(halves({ id: 'a', wrote: [null, null] }, one('a', { from: 'a', at: NOW - 86_400_000 }), NOW), { me: false, them: false });
  assert.deepEqual(halves({ id: 'a', wrote: [null, null] }, one('a', { from: 'a', at: NOW, kind: 'system' }), NOW), { me: false, them: false });
});
test('only friends, only chats that are in the open list, no groups and no requests', () => {
  const F = ['a', 'b', 'c'].map(id => ({ id, wrote: [null, null] as [null, null] })); const l = [one('b'), one('x'), one('a', null, { group: true }), one('c', null, { request: true }), one('a')];
  assert.deepEqual(rings(l, F, NOW).map(r => r.f.id), ['b', 'a']); assert.equal(rings(l, F, NOW, 1).length, 1); assert.equal(rings(l, [{ id: 'b' }], NOW).length, 0, 'an older server says nothing: no ring');
});
