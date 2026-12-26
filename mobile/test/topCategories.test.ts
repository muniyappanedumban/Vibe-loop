import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canOpen, goes, tabsOf, under, type Cat } from '../src/lib/topCategories.ts';
const c = (x: Partial<Cat>): Cat => ({ id: `${x.where}:${x.key}`, where: 'shop', key: 'fashion.shoes', name: 'Shoes', in: 'Shop', of: 'Fashion', n: 6, why: '', ...x });
test('each category opens the part it belongs to', () => {
  assert.deepEqual(goes(c({})), { name: 'ShopSearch', params: { kind: 'fashion.shoes' } }); assert.deepEqual(goes(c({ why: 'top' })), { name: 'ShopSearch', params: { kind: 'fashion.shoes', sort: 'stars' } });
  assert.deepEqual(goes(c({ why: 'new', inside: 3 }), ' runner '), { name: 'ShopSearch', params: { kind: 'fashion.shoes', q: 'runner' } });      // what was searched lies in it: the words stay
  assert.deepEqual(goes(c({ where: 'job', key: 'it', name: 'IT' })), { name: 'Jobs', params: { category: 'it', label: 'IT' } }); assert.deepEqual(goes(c({ where: 'group', key: 'music' })), { name: 'PublicGroups', params: { category: 'music' } });
  assert.deepEqual(goes(c({ where: 'home', key: 'cook' })), { name: 'HomeServices', params: { kind: 'cook' } }); assert.deepEqual(goes(c({ where: 'learn', key: 'x', name: 'Coding' })), { name: 'LearnRouteList', params: { id: 'x', name: 'Coding' } });
  assert.deepEqual(goes(c({ where: 'post', name: 'Food' })), { q: 'Food', tab: 'posts' }); assert.deepEqual(goes(c({ where: 'biz', key: 'beauty' })), { q: 'beauty', tab: 'businesses' }); assert.equal(goes(c({ where: 'later' })), null);
});
test('rows that say something, in one order; a part this app does not know is left out', () => {
  assert.deepEqual(tabsOf({ first: [c({})], new: [], trending: [c({ where: 'later' })], popular: [c({})], you: [c({})] }), ['popular', 'you', 'first']); assert.deepEqual(tabsOf(null), []); assert.equal(canOpen([c({}), c({ where: 'later' })]).length, 1);
});
test('the small line: where it belongs and how much is there', () => {
  assert.equal(under(c({}), '{n} fit', '{n} here'), 'Fashion · 6 here'); assert.equal(under(c({ inside: 2 }), '{n} fit', '{n} here'), 'Fashion · 2 fit'); assert.equal(under(c({ where: 'post', of: null, in: 'Glow' }), '{n} fit', '{n} here'), 'Glow'); assert.equal(under(c({ n: 12400 }), '{n} fit', '{n} here'), 'Fashion · 12.4k here');
});
test('the screens it opens are there and read what they are given', () => {
  const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8') + readFileSync(new URL('../src/screens/MeSections.tsx', import.meta.url), 'utf8');
  for (const s of ['ShopSearch', 'Jobs', 'PublicGroups', 'HomeServices', 'LearnRouteList']) assert.ok(app.includes(s), s);
  for (const [f, w] of [['screens/shop/Find.tsx', 'p.sort'], ['screens/Jobs.tsx', 'route?.params?.category'], ['chat/screens/PublicGroups.tsx', 'route?.params?.category'], ['screens/HomeServices.tsx', 'route?.params?.kind']]) assert.ok(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8').includes(w), f);
});
