import { test } from 'node:test'; import assert from 'node:assert/strict';
import { byPerson, circles } from '../src/lib/storyRow';
const L = [{ id: '1', by: 'a' }, { id: '2', by: 'b' }, { id: '3', by: 'a' }];
test('a person has one circle, and their stories play one after another', () => {
  assert.deepEqual(byPerson(L).map(x => x.id), ['1', '3', '2']);
  assert.deepEqual(circles(byPerson(L), []).map(c => [c.x.by, c.at, c.fresh]), [['a', 0, true], ['b', 2, true]]);
});
test('it opens at the first one not seen; the ring goes quiet only when all were seen', () => {
  assert.deepEqual(circles(L, ['1']).map(c => [c.x.id, c.at, c.fresh]), [['3', 2, true], ['2', 1, true]]);
  assert.deepEqual(circles(L, ['1', '2', '3']).map(c => [c.x.id, c.fresh]), [['1', false], ['2', false]]);
});
