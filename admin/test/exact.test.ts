import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deskHref, deskOf, exactHref } from '../src/exact.ts';
test('an account opens its details, an order opens its own row', () => {
  assert.equal(exactHref({ kind: 'account', id: 'usr_1', desk: null, title: 'A', sub: '' }), '#/users?open=usr_1');
  const h = exactHref({ kind: 'order', id: 'sop_1', desk: 'orders', title: 'LV-2222-3333', sub: '' }); assert.deepEqual(deskOf(h), ['orders', 'sop_1']); assert.deepEqual(deskOf(deskHref('orders')), ['orders', '']);
  for (const x of ['', '#/shop', '#/users?open=usr_1']) assert.equal(deskOf(x), null);
});
