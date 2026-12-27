import { test } from 'node:test'; import assert from 'node:assert/strict';
import { isJoined, orderLoops } from '../src/lib/loopsList';

test('own Loops come first, joined ones after, in their own order', () => {
  const L = [{ id: 'j1', ownerId: 'u1' }, { id: 'o1', ownerId: 'me' }, { id: 'old', }, { id: 'j2', ownerId: 'u2' }, { id: 'o2', ownerId: 'me' }];
  assert.deepEqual(orderLoops(L, 'me').map(l => l.id), ['o1', 'old', 'o2', 'j1', 'j2']);      // a Loop with no owner written (older server) counts as own
  assert.equal(isJoined({ ownerId: 'u1' }, 'me'), true); assert.equal(isJoined({ ownerId: 'me' }, 'me'), false); assert.equal(isJoined({ ownerId: 'u1' }, null), false);
});
