import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { partOf, TONES, bookable, canCancel, canChange, canStop, cut, day, next, tone, without } from '../src/shop/bannerRules';

const b = (id: string, brand = '') => ({ id, version: 1, title: id, text: '', media: null, cta: null, brand: { id: brand, name: brand }, tone: 'a', moving: false, plays: false, sponsored: true, why: [] }) as any;
test('a banner stands after every so many products; every product stays, in its order', () => {
  const list = Array.from({ length: 20 }, (_, i) => i), c = cut(list, 8, 2); assert.deepEqual(c.map(x => x.items.length), [8, 8, 4]); assert.deepEqual(c.map(x => x.banner), [0, 1, null]); assert.deepEqual(c.flatMap(x => x.items), list);
  assert.deepEqual(cut(list, 2, 5), [{ items: list, banner: null }]); assert.deepEqual(cut(list, null, 5).length, 1); assert.deepEqual(cut([], 8, 1), [{ items: [], banner: null }]); assert.equal(cut(list.slice(0, 8), 8, 1)[0].banner, null);
});
test('hidden ones and hidden brands are gone, and an empty place is not drawn', () => {
  const ps = [{ id: 'p', pos: 0, size: 'wide', every: null, items: [b('a', 'x'), b('b', 'y')] }, { id: 'q', pos: 0, size: 'slim', every: null, items: [b('c', 'x')] }] as any;
  assert.deepEqual(without(ps, ['x']).map(p => p.items.map(i => i.id)), [['b']]); assert.deepEqual(without(ps, ['a', 'b', 'c']), []);
});
test('the row goes round, an unknown colour is a safe one, a day is an Indian day', () => { assert.equal(next(2, 3), 0); assert.equal(next(0, 1), 0); assert.deepEqual(tone('nope'), TONES.a); assert.equal(day(Date.UTC(2026, 11, 16, 19)), '2026-12-17'); });
test('a store can stop, cancel or change only when that makes sense, and books only a free place with a price', () => {
  assert.ok(canStop({ state: 'running' }) && !canStop({ state: 'waiting' })); assert.ok(canCancel({ state: 'waiting' }) && !canCancel({ state: 'running' })); assert.ok(canChange({ state: 'waiting' }) && !canChange({ state: 'ended' }));
  const p = (free: number | null, total: number | null, needs: any = null) => ({ free, needs, quote: { total } }) as any; assert.ok(bookable(p(1, 0)) && bookable(p(2, 1180))); assert.ok(!bookable(p(0, 10)) && !bookable(p(1, null)) && !bookable(p(null, 5, 'kind')));
});
test('white words can be read on every colour', () => { const l = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; }; for (const [k, two] of Object.entries(TONES)) for (const c of two) assert.ok(1.05 / (l(c) + 0.05) >= 4.5, `${k} ${c}`); });
test('no banner is near an order, the cart, paying, a map or safety', () => { for (const f of ['screens/shop/Buy', 'screens/shop/Orders', 'screens/shop/Product']) assert.ok(!/shop\/Banners/.test(readFileSync(`src/${f}.tsx`, 'utf8')), f); });
test('Go and the driver’s home belong to lifts, all other pages to the shop', () => { assert.deepEqual((['lift', 'driver', 'store', 'book', 'desk', 'home'] as const).map(partOf), ['lift', 'lift', 'shop', 'shop', 'shop', 'shop']); });
