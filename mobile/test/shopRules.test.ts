import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addsUp, canAskStaff, canBuy, cancelWords, cartStop, columns, findQuery, filtersOn, isVideo, kmText, minuteText, nextDay, nextQty, notNow, NOTHING, payWord, percentOff, pickCompare, starsText, stepsOf, stepWord, wayStop } from '../src/shop/rules';
import type { Cart } from '../src/shop/types';

const t = (_: string, en: string) => en;
const way = { id: 'standard', name: 'Delivery', note: null, fee: 0, open: true };
const cart = (x: Partial<Cart> = {}): Cart => ({ parts: [{ store: { id: 's', name: 'S' }, lines: [{ id: 'l', productId: 'p', variantId: null, name: 'P', variant: null, picture: null, qty: 1, price: 500, was: null, problem: null, max: 3 }], ways: [way], way: 'standard', noReturn: [] }], costs: [{ key: 'g', name: 'Products', amount: 500 }], total: 500, mark: 'm', gstIncluded: true, count: 1, address: { id: 'a', label: 'Home', name: 'N', phone: '', text: '', pin: '636701' }, callOnArrival: false, offer: null, points: null, ...x });

test('the search asks only for what was chosen, rupees go out as paise', () => { assert.equal(findQuery(NOTHING), ''); assert.equal(findQuery({ ...NOTHING, q: ' cotton sari ', max: 500, stock: true }, 'c1'), 'q=cotton%20sari&max=50000&stock=1&cursor=c1'); assert.equal(filtersOn({ ...NOTHING, q: 'x', sort: 'new', min: 1, max: 2, km: 3 }), 2); });
test('percent off never promises more than it is', () => { assert.equal(percentOff(5401, 6000), 9); assert.equal(percentOff(6000, 6000), null); assert.equal(percentOff(null, 6000), null); assert.equal(percentOff(5999, 6000), null); });
test('no price, sold out or another store’s page: not for the cart', () => { const p = { way: 'standard' as const, price: 100, stock: 2 }; assert.ok(canBuy(p)); assert.ok(canBuy({ ...p, stock: null })); assert.ok(!canBuy({ ...p, stock: 0 })); assert.ok(!canBuy({ ...p, price: null })); assert.ok(!canBuy({ ...p, way: 'online' })); });
test('the number in the cart stays between nothing and what is left', () => { assert.equal(nextQty(1, -1, 3), 0); assert.equal(nextQty(3, 1, 3), 3); assert.equal(nextQty(999, 1, null), 999); assert.equal(nextQty(5, 1, 2), 2); });
test('an order can’t go on when the lines don’t add up to the total', () => { assert.ok(addsUp([{ key: 'a', name: '', amount: 500 }, { key: 'o', name: '', amount: -50 }], 450)); assert.equal(cartStop(cart()), null); assert.equal(cartStop(cart({ total: 499 })), 'sum'); assert.equal(cartStop(cart({ parts: [] })), 'empty'); const bad = cart(); bad.parts[0].lines[0].problem = 'Sold out'; assert.equal(cartStop(bad), 'line'); });
test('an address is needed unless everything is collected; a closed way doesn’t count', () => { assert.equal(wayStop(cart()), null); assert.equal(wayStop(cart({ address: null })), 'address'); const c = cart({ address: null }); c.parts[0] = { ...c.parts[0], way: 'collect', ways: [{ ...way, id: 'collect' }] }; assert.equal(wayStop(c), null); const s = cart(); s.parts[0] = { ...s.parts[0], ways: [{ ...way, open: false }] }; assert.equal(wayStop(s), 'way'); });
test('steps: what is done, then what comes; a part that ended early shows only what happened', () => { const steps = [{ state: 'placed' as const, at: 1 }, { state: 'accepted' as const, at: 2 }]; assert.deepEqual(stepsOf({ state: 'accepted', steps, collect: null }).map(s => [s.state, s.at]), [['placed', 1], ['accepted', 2], ['packed', null], ['picked_up', null], ['delivered', null]]); assert.equal(stepsOf({ state: 'accepted', steps, collect: { code: 'x', until: null } }).length, 4); assert.equal(stepsOf({ state: 'cancelled', steps: [steps[0], { state: 'cancelled', at: 3 }], collect: null }).length, 2); assert.equal(stepWord({ state: 'placed', at: 1 }, t), 'Ordered'); assert.equal(stepWord({ state: 'placed', at: null }, t), 'Waiting for the shop'); });
test('small words', () => { assert.equal(starsText(null, 0, t), 'No reviews yet'); assert.equal(starsText(4.6, 38, t), '4.6 stars, 38 reviews'); assert.equal(starsText(5, 1, t), '5.0 stars, 1 review'); assert.equal(kmText(0.32), '300 m'); assert.equal(kmText(1.2), '1.2 km'); assert.equal(minuteText(420), '7:00 am'); assert.equal(minuteText(0), '12:00 am'); assert.equal(minuteText(1020), '5:00 pm'); assert.equal(nextDay(Date.UTC(2026, 11, 19, 10)), 6); assert.equal(columns(354), 2); assert.equal(columns(1080), 5); });
test('four to compare at most', () => { assert.deepEqual(pickCompare(['a'], 'b'), ['a', 'b']); assert.deepEqual(pickCompare(['a', 'b'], 'a'), ['b']); const four = ['a', 'b', 'c', 'd']; assert.equal(pickCompare(four, 'e'), four); });
test('no made-up products or prices live in the app, and my orders stay open when the shop is off', () => { const all = ['bits', 'Find', 'Product', 'Buy', 'Orders', 'Mine'].map(f => readFileSync(`src/screens/shop/${f}.tsx`, 'utf8')); assert.ok(!all.some(s => /sample|Kaveri|Selvi/i.test(s))); assert.equal((all[4].match(/<ShopPage /g) ?? []).length, (all[4].match(/<ShopPage kept/g) ?? []).length); const sw = readFileSync('src/lib/sectionSwitches.ts', 'utf8'); for (const r of ['ShopOrders', 'ShopOrder', 'ShopProblem', 'ShopBill', 'ShopRepeats']) assert.ok(!new RegExp(`\\b${r}: \\['shop`).test(sw), r); for (const r of ['ShopHome', 'ShopCart', 'ShopCheckout']) assert.ok(new RegExp(`\\b${r}: \\['shop`).test(sw), r); });
test('closed or out of stock: it can be seen and not ordered, and says why', () => { const p = { way: 'quick' as const, price: 100, stock: 2, storeOpen: false, opensAt: '9:00' }; assert.ok(!canBuy(p)); assert.equal(notNow(p, t), 'Opens at 9:00'); assert.equal(notNow({ ...p, opensAt: null }, t), 'Closed now'); assert.equal(notNow({ ...p, stock: 0 }, t), 'Out of stock'); assert.equal(notNow({ ...p, storeOpen: true }, t), null); assert.equal(notNow({ ...p, way: 'online' }, t), null); });
test('asking staff, the way it was paid, a video among the pictures', () => {
  assert.equal(canAskStaff({ state: 'refused', at: 5 }, 6), true); assert.equal(canAskStaff({ state: 'open', at: 0 }, 1000), false); assert.equal(canAskStaff({ state: 'open', at: 0 }, 172_800_001), true); assert.equal(canAskStaff({ state: 'staff', at: 0 }, 9e9), false); assert.equal(canAskStaff(null, 1), false);
  assert.equal(payWord('cash', t), 'Cash when it comes'); assert.equal(payWord('something', t), 'Online');
  assert.equal(isVideo('/media/a.mp4'), true); assert.equal(isVideo('/media/a.jpg'), false); assert.equal(isVideo(null), false);
});
test('refund steps follow the server: asked, on the way, refunded; cash has one step; a stopped one ends the line', async () => {
  const { refundLine } = await import('../src/shop/rules.ts'); const t = (_k: string, en: string) => en;
  const base = { asked: 1, byHand: false, sent: null, done: null, stopped: false, stoppedAt: null };
  assert.deepEqual(refundLine(base, t).map(s => [s.word, s.at, s.on]), [['Asked', 1, true], ['On the way', null, false], ['Refunded', null, false]]);
  assert.deepEqual(refundLine({ ...base, sent: 2, done: 3 }, t).map(s => s.at), [1, 2, 3]);
  assert.deepEqual(refundLine({ ...base, done: 3 }, t).map(s => s.on), [true, true, true]);      // sent day unknown: the step is done, without a day
  assert.equal(refundLine({ ...base, byHand: true }, t).length, 2); assert.equal(refundLine({ ...base, stopped: true, stoppedAt: 4 }, t)[1].bad, true);
});

test('the cancel words say each shop\'s own rule', () => {
  const t = (_: string, d: string) => d, a = { name: 'A', after: false }, b = { name: 'B', after: true };
  assert.match(cancelWords([a], t), /until the shop accepts/); assert.match(cancelWords([b], t), /until the order is packed/); assert.match(cancelWords([a, b], t), /At B you can cancel until it is packed/);
});
test('finding food: only what was chosen is asked, and it counts as a filter', async () => { const { nearQuery, ANY_FOOD } = await import('../src/shop/rules');
  assert.equal(nearQuery(null), ''); assert.equal(nearQuery({ ...ANY_FOOD, food: false }), ''); assert.equal(nearQuery({ food: true, open: true, way: 'collect', cuisine: 'south-indian', veg: 'veg', q: ' masala dosa ' }), '&food=1&open=1&way=collect&cuisine=south-indian&veg=veg&q=masala%20dosa');
  assert.equal(findQuery({ ...NOTHING, cuisine: 'tamil', veg: 'egg' }), 'cuisine=tamil&veg=egg'); assert.equal(filtersOn({ ...NOTHING, cuisine: 'tamil', veg: 'egg' }), 2); });
