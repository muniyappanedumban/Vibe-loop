import test from 'node:test';
import assert from 'node:assert/strict';
import { byId, count, find, pick, room } from '../src/lib/algoTopics.ts';
const T = [{ id: 'food', name: 'Food' }, { id: 'street', name: 'Street food', parent: 'food' }, { id: 'travel', name: 'Travel' }];
test('a tap adds, moves between lists, and takes out again', () => {
  const a = pick({ more: [], less: [] }, 'food', 'more'); assert.deepEqual(a, { more: ['food'], less: [] });
  const b = pick(a, 'food', 'less'); assert.deepEqual(b, { more: [], less: ['food'] });
  assert.deepEqual(pick(b, 'food', 'less'), { more: [], less: [] }); assert.deepEqual(a, { more: ['food'], less: [] });
});
test('full: a chosen topic still moves, a new one does not fit', () => {
  const p = { more: ['food'], less: ['travel'] }; assert.equal(count(p), 2); assert.equal(room(p, 'food', 2), true); assert.equal(room(p, 'street', 2), false); assert.equal(room(p, 'street', 3), true);
});
test('search: names that start with the words come first; unknown ids are left out', () => {
  assert.deepEqual(find(T, ' FOOD ').map(t => t.id), ['food', 'street']); assert.equal(find(T, '').length, 3); assert.equal(find(T, 'zzz').length, 0);
  assert.deepEqual(byId(T, ['travel', 'gone']).map(t => t.id), ['travel']);
});
