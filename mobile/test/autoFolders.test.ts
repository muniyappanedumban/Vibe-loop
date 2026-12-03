import { test } from 'node:test'; import assert from 'node:assert/strict';
import { autoFolders, byName } from '../src/chat/autoFolders';
const g = (id: string, title: string, ids: string[], folder: string | null = null, x = {}) => ({ id, title, group: true, folder, members: ids.map(i => ({ id: i })), ...x });
const p = (id: string, who: string, folder: string | null = null) => ({ id, title: who, group: false, folder, members: [{ id: who }] });
test('group names', () => {
  assert.equal(byName('Sharma Family'), 'family'); assert.equal(byName('Office 3rd floor'), 'work'); assert.equal(byName('हमारा परिवार'), 'family');
  assert.equal(byName('Homework'), null); assert.equal(byName('Workout gang'), null); assert.equal(byName('Work family'), null); assert.equal(byName('Goa trip'), null);
});
test('people are sorted by the small groups you share; both kinds = not sorted', () => {
  const r = autoFolders([g('f', 'Family', ['a', 'b']), g('w', 'Office', ['b', 'c']), p('1', 'a'), p('2', 'b'), p('3', 'c'), p('4', 'd')]);
  assert.deepEqual(r, { f: 'family', w: 'work', 1: 'family', 3: 'work' });
});
test('the person’s own choice wins, requests and large groups say nothing', () => {
  const many = Array.from({ length: 31 }, (_, i) => `m${i}`);
  assert.deepEqual(autoFolders([g('f', 'Goa trip', ['a'], 'family'), p('1', 'a'), p('2', 'a', 'friends')]), { 1: 'family' });
  assert.deepEqual(autoFolders([g('f', 'Family', ['a'], 'friends'), p('1', 'a')]), {});
  assert.deepEqual(autoFolders([g('f', 'Family', ['a'], null, { request: true }), p('1', 'a')]), {});
  assert.deepEqual(autoFolders([g('f', 'Family', many), p('1', 'm1')]), { f: 'family' });
  assert.deepEqual(autoFolders([g('f', 'Family', ['a']), p('1', 'a')], ['f']), {}); assert.deepEqual(autoFolders([g('f', 'Family', ['a']), p('1', 'a')], ['1']), { f: 'family' });
});
