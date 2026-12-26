import { test } from 'node:test'; import assert from 'node:assert/strict';
import { nextPart, onlyNew, withPart } from '../src/lib/nextPart.ts';
test('the next part of a list, in each of the ways the server says it', () => {
  assert.equal(nextPart('/me/likes', { items: [1], nextCursor: 40 }), '/me/likes?cursor=40'); assert.equal(nextPart('/me/likes?cursor=40', { items: [1], nextCursor: 80 }), '/me/likes?cursor=80');
  assert.equal(nextPart('/me/orders?limit=50', { orders: [], next: 17 }), '/me/orders?limit=50&before=17'); assert.equal(nextPart('/towns/find?q=a', { items: [], next: 30 }, 'offset'), '/towns/find?q=a&offset=30');
  assert.equal(nextPart('/hiring/jobs?q=cook', { items: Array(30).fill(0), offset: 0, limit: 30 }), '/hiring/jobs?q=cook&offset=30'); assert.equal(nextPart('/hiring/jobs?', { items: Array(30).fill(0), offset: 30, limit: 30 }), '/hiring/jobs?offset=60');
  assert.equal(withPart('/x', 'before', '17:abc/é'), '/x?before=17%3Aabc%2F%C3%A9');
});
test('the end of a list', () => {
  for (const a of [null, undefined, [], { items: [] }, { items: [1], next: null }, { items: [1], nextCursor: null }, { items: Array(12).fill(0), offset: 30, limit: 30 }]) assert.equal(nextPart('/x', a), null);
  assert.equal(nextPart('/x', { items: [1], nextCursor: 0 }), '/x?cursor=0', 'nought is a place, not the end');
});
test('a line that moved down is shown once', () => {
  assert.deepEqual(onlyNew([{ id: 'a' }, { id: 'b' }], [{ id: 'b' }, { id: 'c' }, { id: 'c' }, { id: 'd' }]).map(x => x.id), ['c', 'd']); assert.equal(onlyNew([{ t: 1 }] as any[], [{ t: 1 }, { t: 2 }]).length, 2, 'lines without an id all stay');
});
