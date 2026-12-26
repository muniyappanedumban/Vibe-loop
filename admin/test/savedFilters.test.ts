import test from 'node:test';
import assert from 'node:assert/strict';
import { addSaved, activeCount } from '../src/savedFilters';

test('saves only filters that are on, newest first, same name replaced', () => {
  let l = addSaved([], 'New TN', { state: 'TN', status: '' });
  assert.deepEqual(l, [{ name: 'New TN', f: { state: 'TN' } }]);
  l = addSaved(l, 'new tn', { state: 'KA' });
  assert.equal(l.length, 1); assert.equal(l[0].f.state, 'KA');
});
test('no name or no filters: nothing saved', () => {
  assert.deepEqual(addSaved([], '  ', { a: '1' }), []);
  assert.deepEqual(addSaved([], 'x', { a: '' }), []);
  assert.equal(activeCount({ a: '1', b: '' }), 1);
});
