import { test } from 'node:test';
import assert from 'node:assert/strict';
import { changed, choose, ownChanged, ownProblem, placesOf, preview, reasonOk, type PlaceItem } from '../src/simplePlaces.ts';

const it = (id: string, place: PlaceItem['place'], on = true): PlaceItem => ({ id, name: id.toUpperCase(), route: id, needs: on ? null : id, place, on });
const items = [it('a', 'tools'), it('b', 'home'), it('c', 'tools', false), it('d', 'hidden')];

test('Home holds one item: a new one moves the old one to Tools', () => {
  const n = choose(placesOf(items), 'a', 'home');
  assert.deepEqual(n, { a: 'home', b: 'tools', c: 'tools', d: 'hidden' });
  assert.deepEqual(changed(placesOf(items), n).sort(), ['a', 'b']);
  assert.deepEqual(changed(placesOf(items), choose(placesOf(items), 'a', 'tools')), []);
});
test('the preview leaves out an item whose switch is off and an item not listed', () => {
  assert.deepEqual(preview(items, placesOf(items)), { home: 'B', tools: ['A'] });
  assert.deepEqual(preview(items, choose(placesOf(items), 'c', 'home')), { home: null, tools: ['A', 'B'] });
});
test('a reason is 5 to 300 characters', () => {
  assert.equal(reasonOk('  ok  '), false); assert.equal(reasonOk(null), false); assert.equal(reasonOk('simple home'), true); assert.equal(reasonOk('x'.repeat(301)), false);
});
test('LoopVib names: only real changes, and no two places in one bar with one name', () => {
  assert.deepEqual(ownChanged({ watch: 'Watch', make: 'Make' }, { watch: 'Watch ', make: 'Create' }), ['make']);
  assert.equal(ownProblem({ home: 'Home', watch: 'Watch', make: '' }), null); assert.match(ownProblem({ home: 'Home', watch: 'home' })!, /same name/);
});
