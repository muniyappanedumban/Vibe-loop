import { test } from 'node:test'; import assert from 'node:assert/strict';
import { albumOf, boxOf, cityOf, clothSaid, curtainLive, curtainSale, isCloth, jewelOf, notNatural, shineOf, DISH_KINDS, doorFacts, drawnOf, duelRounds, fetched, fitting, isDish, minuteOf, othersShares, pantry, pictureList, placeIn, sameThing, spiceOf, tableShares, timed, warmFacts, warmNow } from '../src/lib/live27/shopReal';
const step = (state: any, at: number) => ({ state, at });
test('pictures: each once, a missing one leaves its thing without', () => {
  const p = pictureList(['a', null, 'b', 'a', 'c'], 2); assert.deepEqual(p, { list: ['a', 'b'], at: [0, -1, 1, 0, -1] });
  assert.deepEqual(albumOf([null, 'B']), { album: ['B', 'B'], to: [-1, 0] }); assert.deepEqual(albumOf([null]), { to: [-1] });
  assert.equal(drawnOf('Onions, sliced'), ''.concat('f_L_onio')); assert.equal(drawnOf('Onion powder'), ''); assert.equal(drawnOf('Coconut milk'), ''); assert.equal(drawnOf('Eggplant'), ''); assert.equal(drawnOf('Rice'), '');
});
test('the door clock knows only what happened, and a time only from the store', () => {
  const word = (s: any) => s.state; const f = doorFacts({ state: 'accepted', steps: [step('placed', 10), step('accepted', 20)], collect: null, times: null }, word)!;
  assert.equal(f.steps.length, 5); assert.deepEqual(f.steps.map(s => s.at), [10, 20, null, null, null]); assert.ok(f.steps.every(s => s.about === null) && !f.over);
  const t = doorFacts({ state: 'packed', steps: [step('placed', 10), step('packed', 30)], collect: null, times: { ready: { about: 25, at: 30, late: 0 }, picked: { about: 40, at: null, late: 0 }, arrive: { about: 60, at: null, late: 0 } } }, word)!; assert.deepEqual(t.steps.map(s => s.about), [null, null, 40, 60]);
  const end = doorFacts({ state: 'cancelled', steps: [step('placed', 10), step('cancelled', 20)], collect: null, times: null }, word)!; assert.ok(end.over && end.steps.length === 2);
  assert.equal(doorFacts({ state: 'placed', steps: [], collect: null, times: null }, word), null);
});
test('an order without times has no clock; one that is fetched has no way to the door', () => {
  assert.ok(timed({ id: 'o1', way: 'store' } as any)); assert.ok(!timed({ id: 'biz-9', way: 'store' } as any) && !timed({ id: 'o2', way: 'outside' } as any));
  const p = { state: 'placed', steps: [step('placed', 10)], collect: null, times: null, service: 'collect' } as any; assert.ok(fetched(p) && fetched({ service: 'quick', collect: { code: '1', until: null } }) && !fetched({ service: 'quick', collect: null }));
  assert.deepEqual(doorFacts(p, s => s.state)!.steps.map(s => s.name), ['placed', 'accepted', 'packed', 'delivered']); assert.equal(doorFacts({ ...p, service: 'quick' }, s => s.state)!.steps.length, 5);
});
test('a dish under the lid: cooked meals and home food, but no batter and no pickle', () => {
  assert.deepEqual(DISH_KINDS, ['meals', 'food']); const p = (kind: string, km: number | null = 1, price: number | null = 100) => ({ kind, km, price }); assert.ok(isDish(p('meals')) && isDish(p('meals.breakfast')) && isDish(p('food.snacks')));
  assert.ok(!isDish(p('food.pickles')) && !isDish(p('food.batter')) && !isDish(p('meals', null)) && !isDish(p('meals', 1, null)));
});
test('minutes since the kitchen: not before it is packed, not for one that was cancelled, not for hours', () => {
  assert.equal(warmFacts({ state: 'accepted', steps: [step('placed', 1), step('accepted', 2)] }), null); assert.deepEqual(warmFacts({ state: 'picked_up', steps: [step('packed', 5), step('picked_up', 9)] }), { packed: 5, left: 9, here: null });
  assert.equal(warmFacts({ state: 'came_back', steps: [step('packed', 5)] }), null); assert.ok(warmNow({ state: 'packed', steps: [step('packed', 5)] }, 1000)); assert.ok(!warmNow({ state: 'delivered', steps: [step('packed', 5)] }, 5 * 3_600_000));
});
test('two in the ring: only facts both have; the same is the same; a swap has no price round', () => {
  const say = { price: 'P', stars: 'S', near: 'N', money: String, km: (n: number) => n.toFixed(1), star: (s: number) => String(s) }, a = { price: 100, stars: 4, reviews: 3, km: 1.01 }, b = { price: 90, stars: 4.5, reviews: 2, km: 1.02 };
  assert.deepEqual(duelRounds(a, b, say).map(r => [r.name, r.w]), [['P', 1], ['S', 1], ['N', -1]]); assert.deepEqual(duelRounds(a, { ...b, stars: null, km: null }, say, false), []); assert.equal(duelRounds({ ...a, price: 90 }, b, say)[0].w, -1);
});
test('the town: every kitchen has its own square, and no time is made up', () => {
  const s = Array.from({ length: 12 }, (_, i) => ({ id: `s${i}`, name: `K${i}`, lat: 12 + (i % 2) * 0.0001, lng: 78, km: i + 1 })), c = cityOf(s, id => (id === 's1' ? { from: 10, to: 20 } : null)); assert.equal(new Set(c.map(q => q.y * 16 + q.x)).size, 12); assert.ok(c.every(q => q.x >= 0 && q.x < 16 && q.y >= 0 && q.y < 16));
  assert.ok(c[0].near! > c[11].near!); assert.equal(c[0].fast, null); assert.ok(c[1].fast! > 0); assert.deepEqual(cityOf([{ id: 'x', name: 'X', lat: null, lng: null, km: null }], () => null), []);
});
test('the table: the parts add up to the paisa, nobody pays for a dish nobody shares, under a rupee is not asked', () => {
  const r = tableShares([{ name: 'Dosa', price: 10000, who: ['me', 'a', 'b'] }, { name: 'Tea', price: 500, who: [] }, { name: 'Water', price: 90, who: ['b'] }], ['me', 'a', 'b']); assert.deepEqual(r.of, { me: 3334, a: 3333, b: 3423 }); assert.equal(r.total, 10590); assert.equal(r.open, 500); assert.equal(r.of.me + r.of.a + r.of.b + r.open, r.total);
  assert.deepEqual(othersShares({ me: 5, a: 99, b: 100, c: 0 }, 'me'), { shares: { b: 100 }, small: ['a'] });
  const gone = tableShares([{ name: 'Dosa', price: 300, who: ['left', 'me'] }], ['me']); assert.equal(gone.of.me, 300);
});
test('the fridge: the same thing, not a word that is only in it', () => {
  assert.ok(sameThing('Onion', 'Onions, sliced') && sameThing('tomato', 'Fresh tomatoes')); assert.ok(!sameThing('Milk', 'Coconut milk') && !sameThing('Rice', 'Rice flour') && !sameThing('', 'Salt'));
  assert.ok(sameThing('Rice', 'Basmati rice') && sameThing('rice', 'Cooked basmati rice, cooled') && sameThing('Dal', 'Toor dal') && sameThing('Milk', 'Cow milk') && sameThing('Green chilli', 'green chillis')); assert.ok(!sameThing('Rice', 'Rice vinegar') && !sameThing('Rice', 'Rice noodles') && !sameThing('Basmati rice', 'Rice') && !sameThing('Rice', 'Licorice'));
  for (const [h, x] of [['Butter', 'Peanut butter'], ['Potato', 'Sweet potatoes'], ['Onion', 'Spring onion'], ['Flour', 'Rice flour'], ['Powder', 'Chilli powder'], ['Leaves', 'Curry leaves'], ['Water', 'Rose water'], ['Cream', 'Ice cream']]) assert.ok(!sameThing(h, x), x);
  const R = [{ slug: 'b', title: 'B', has: ['Rice', 'Dal', 'Salt'] }, { slug: 'a', title: 'A', has: ['Rice', 'Salt'] }, { slug: 'z', title: 'Z', has: ['Fish'] }, { slug: 'n', title: 'N' }]; assert.deepEqual(fitting(R, ['Rice', 'Salt'], 1).map(f => [f.slug, f.miss]), [['a', []], ['b', ['Dal']]]); assert.deepEqual(fitting(R, ['Oil'], 5), []);
  assert.deepEqual(pantry(R, 2), ['Rice', 'Salt']);
});
test('spice: only real levels, calm to fire', () => {
  const c = (...n: string[]) => n.map((name, i) => ({ id: String(i), name })); assert.deepEqual(spiceOf(c('Extra spicy', 'Less spicy', 'Extra cheese', 'Medium')).map(x => x.name), ['Less spicy', 'Medium', 'Extra spicy']);
  assert.deepEqual(spiceOf(c('Mild', 'Very hot', 'Extra spicy')).map(x => x.name), ['Mild', 'Very hot', 'Extra spicy']); assert.deepEqual(spiceOf(c('Very hot', 'Extra spicy')), []); assert.deepEqual(spiceOf(c('Mild', 'Less spicy', 'Medium', 'Hot', 'Spicy', 'Very hot', 'Extra spicy')), []);
  assert.deepEqual(spiceOf(c('Small', 'Medium', 'Large')), []); assert.deepEqual(spiceOf(c('Extra cheese', 'Less spicy')), []); assert.deepEqual(spiceOf(undefined), []);
});
test('what the page says is checked', () => {
  assert.deepEqual(boxOf('can:12,chips:4,<b>:1,x:0,tub:9999'), [{ k: 'can', n: 12 }, { k: 'chips', n: 4 }]); assert.deepEqual(boxOf(4), []); assert.equal(placeIn(2, 2), null); assert.equal(placeIn(1.5, 9), null); assert.equal(placeIn('1', 9), null); assert.equal(placeIn(0, 1), 0);
  assert.equal(minuteOf('07:30'), 450); assert.equal(minuteOf('25:00'), null); assert.equal(minuteOf('24:00'), 1439); assert.equal(minuteOf(null), null);
});

test('cloth and stone: only what the store wrote', () => {
  const f = (o: object) => Object.entries(o).map(([name, value]) => ({ name, value: String(value) }));
  assert.ok(isCloth({ kind: 'fashion.saris' }) && isCloth({ kind: 'craft', details: f({ Cloth: 'Cotton' }) })); assert.ok(!isCloth({ kind: 'fashion.shoes', details: f({ Cloth: 'Canvas' }) }) && !isCloth({ kind: 'grocery' }) && !isCloth({}));
  assert.deepEqual(['Kanchipuram silk with zari', 'Pure Silk', 'Cotton silk', 'Velvet', 'Blue denim', 'Polyester', '', 'Mulberry silk', 'Handloom silk', 'Handloom cotton', 'Handloom', 'Mulmul', 'Mul'].map(shineOf), ['Brocade', 'Silk', 'Ikat', 'Velvet', 'Denim', '', '', 'Silk', 'Silk', 'Ikat', 'Ikat', 'Ikat', 'Ikat']); assert.equal(clothSaid(f({ Colour: 'Red', Cloth: ' Khadi ' })), 'Khadi');
  assert.deepEqual(jewelOf(f({ Stone: 'Ruby', 'Stone size': '0.5 carat', Metal: 'White gold' })), { m: 1, stone: 'Ruby', size: '0.5 carat', metal: 'White gold', k: 'white' }); assert.equal(jewelOf(f({ Stone: 'Diamond', Metal: 'Gold 22K' }))!.k, 'gold');
  for (const s of ['No stone', 'Another stone', 'Diamond and ruby', 'Glass like diamond', 'Imitation emerald', '']) assert.equal(jewelOf(f({ Stone: s })), null, s); assert.equal(jewelOf(f({ Colour: 'Ruby' })), null);
});
test('a stone that is no natural one is never drawn as one, and is called what the store calls it', () => {
  const f = (Stone: string, more: object = {}) => Object.entries({ Stone, ...more }).map(([name, value]) => ({ name, value: String(value) }));
  for (const s of ['American diamond', 'CZ diamond', 'Cubic zirconia diamond', 'Artificial ruby', 'Simulated sapphire', 'Imitation emerald', 'AD diamond']) { assert.equal(jewelOf(f(s)), null, s); assert.equal(notNatural(f(s)), 'imitation', s); }
  for (const s of ['Lab grown diamond', 'Synthetic ruby', 'CVD diamond']) { assert.equal(jewelOf(f(s)), null, s); assert.equal(notNatural(f(s)), 'lab', s); }
  assert.equal(jewelOf(f('Diamond'), 'American diamond ring'), null); assert.equal(jewelOf(f('Ruby', { 'Stone type': 'Imitation' })), null); assert.equal(jewelOf(f('Diamond cut')), null); assert.equal(notNatural(f('Ruby'), 'American style ring'), ''); assert.equal(notNatural(f('Diamond, not lab grown')), '');
  assert.equal(jewelOf(f('Emerald-cut diamond'), 'Ring')!.m, 0); assert.deepEqual(['Gold 22K', 'Rose gold', 'Sterling silver', 'Titanium', ''].map(Metal => jewelOf(f('Ruby', Metal ? { Metal } : {}))!.k), ['gold', 'rose', 'white', '', '']);
});
test('the curtain: the time and the numbers of the server, whose turn it is, and a live that really began', () => {
  const r = { open: true, from: 5000, until: 9000, left: 3, waiting: 2, price: 100, state: 'wait', turnUntil: null as number | null }, is = { from: 5000, until: 9000, left: 3, wait: 2, skew: 3000, turn: 0, line: true };
  assert.deepEqual(curtainSale({ ...r, now: 10_400 }, 7000), is); assert.deepEqual(curtainSale({ ...r, now: 10_400, state: 'turn', turnUntil: 12_000 }, 7000), { ...is, turn: 12_000, line: false }); assert.equal(curtainSale({ ...r, now: 10_400, state: 'turn', turnUntil: 9900 }, 7000)!.turn, 0); assert.equal(curtainSale({ ...r, state: 'done' }, 0)!.line, false); assert.equal(curtainSale({ ...r, open: false }, 0), null);
  const v = { id: 'x', title: 'Talk', at: 50_000, reminders: 4, now: 40_000 }, at = (state: any) => curtainLive({ ...v, state }, 10_000), out = { name: 'Talk', from: 50_000, asked: 4, go: false, late: false, skew: 30_000 };
  assert.deepEqual(at('planned'), out); assert.deepEqual(at('late'), { ...out, late: true }); assert.deepEqual(at('live'), { ...out, asked: 0, go: true }); for (const s of ['missed', 'over', 'off']) assert.equal(at(s), null, s);
});
