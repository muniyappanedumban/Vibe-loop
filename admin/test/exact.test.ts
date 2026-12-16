import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deskOf, exactHref } from '../src/exact.ts';
test('an account opens its details, an order opens its own row', () => {
  assert.equal(exactHref({ kind: 'account', id: 'usr_1', desk: null, title: 'A', sub: '' }), '#/users?open=usr_1');
  const h = exactHref({ kind: 'order', id: 'sop_1', desk: 'orders', title: 'LV-2222-3333', sub: '' }); assert.deepEqual(deskOf(h), ['orders', 'sop_1']);
  for (const x of ['', '#/shop', '#/shop?desk=orders', '#/users?open=usr_1']) assert.equal(deskOf(x), null);
});
