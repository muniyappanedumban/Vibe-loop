import test from 'node:test'; import assert from 'node:assert/strict';
import { isShopCard, newQty, orderPage, stepsOf, toggle } from '../src/lib/shopHush.ts';
const store = { id: 's1', name: 'Selvi' };
test('only a card this app knows; anything else is read as its words', () => {
  assert.ok(isShopCard({ type: 'shop', k: 'row', store, items: [{}], mine: false })); assert.ok(isShopCard({ type: 'shop', k: 'order', store, steps: [], lines: [], part: 'p' }));
  for (const x of [null, undefined, 'shop', { type: 'shop', gone: true }, { type: 'shop', k: 'row', items: [] }, { type: 'shop', k: 'new' }, { order: 'o1' }]) assert.equal(isShopCard(x), false);
});
test('add goes on top of the cart, order never asks for more than was chosen, and never above the stock', () => {
  assert.equal(newQty(2, 3, false, null), 5); assert.equal(newQty(2, 3, true, null), 3); assert.equal(newQty(4, 1, true, null), 4); assert.equal(newQty(4, 3, false, 5), 5);
});
test('the card opens the page of its own side', () => { assert.deepEqual(orderPage({ side: 'buyer', order: 'o', part: 'p', store }), { name: 'ShopOrder', params: { id: 'o' } }); assert.deepEqual(orderPage({ side: 'store', order: 'o', part: 'p', store }), { name: 'ShopStoreOrder', params: { id: 's1', part: 'p' } }); });
test('steps: what was, what comes, and an end that is not a delivery', () => {
  const s = stepsOf({ state: 'accepted', collect: false, steps: [{ state: 'placed', at: 1 }, { state: 'accepted', at: 2 }] });
  assert.deepEqual(s.map(x => [x.state, x.done, x.now, x.at]), [['placed', true, false, 1], ['accepted', true, true, 2], ['packed', false, false, null], ['picked_up', false, false, null], ['delivered', false, false, null]]);
  assert.ok(!stepsOf({ state: 'placed', collect: true, steps: [] }).some(x => x.state === 'picked_up'));
  assert.deepEqual(stepsOf({ state: 'cancelled', collect: false, steps: [{ state: 'placed', at: 1 }, { state: 'cancelled', at: 3 }] }).map(x => [x.state, x.end]), [['placed', false], ['cancelled', true]]);
});
test('ten at most', () => { assert.deepEqual(toggle(['a'], 'a', 10), []); assert.deepEqual(toggle(['a'], 'b', 1), ['a']); });
