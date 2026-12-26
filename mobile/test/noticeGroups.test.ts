// The filters of the notifications list: every kind the server sends stands under a plain word, no filter is empty, and older ones are added once.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addOlder, olderPath, groupOf, groupsIn, inFilter, knownKind } from '../src/lib/noticeGroups.ts';

const N = (id: string, kind: string, read = false) => ({ id, kind, read });
test('every kind the server puts into a push category has a place', () => {
  const py = readFileSync(new URL('../../backend/app/push.py', import.meta.url), 'utf8'); const map = py.slice(py.indexOf('CATEGORY = {'), py.indexOf('CATEGORIES = ('));
  const kinds = [...map.matchAll(/"(\w+)": "\w+"/g)].map(m => m[1]); assert.ok(kinds.length > 30);
  assert.deepEqual(kinds.filter(k => !knownKind(k)), []);
});
test('a like, a follow and a comment are people; a payment is money; a sign-in warning is the account; an unknown kind is never lost', () => {
  assert.deepEqual(['like', 'follow', 'comment', 'reaction'].map(groupOf), Array(4).fill('people'));
  assert.deepEqual(['payment', 'orders', 'security', 'system', 'something_new', 'toString'].map(groupOf), ['money', 'work', 'account', 'loopvib', 'loopvib', 'loopvib']);
});
test('only filters with something are offered, always in the same order', () => {
  const list = [N('1', 'system', true), N('2', 'payment'), N('3', 'like', true)]; assert.deepEqual(groupsIn(list), ['people', 'money', 'loopvib']); assert.deepEqual(groupsIn([]), []);
  for (const g of groupsIn(list)) assert.ok(list.some(n => inFilter(g, n)));
  assert.deepEqual(list.filter(n => inFilter('unread', n)).map(n => n.id), ['2']); assert.equal(list.filter(n => inFilter('all', n)).length, 3);
});
test('older ones are added once, even when the same page comes twice', () => {
  const page = [N('a', 'like'), N('b', 'like')]; assert.deepEqual(addOlder(addOlder([], page), page).map(n => n.id), ['a', 'b']); assert.deepEqual(addOlder([N('a', 'like')], [N('b', 'like'), N('b', 'like')]).map(n => n.id), ['a', 'b']);
});

test('older notices are asked for by time and id, so none of the same moment is skipped', () => {
  assert.equal(olderPath({ id: 'ntc_a1', at: 1766700000000 }), '/notices?before=1766700000000&beforeId=ntc_a1&limit=30');
});
