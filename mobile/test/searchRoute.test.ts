// R187: every search result that can open something opens the right screen with its own id; the rest open nothing.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { resultRoute, OPENS } from '../src/lib/searchRoute';

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
const addons = readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8');
// screens in the stack: App.tsx's STACK, plus ADDON_SCREENS (Object.assign(ADDON_SCREENS, { ... }) in extras/index.ts), which App spreads in
const registered = (n: string) => new RegExp(`\\b${n}\\b`).test(app) || new RegExp(`Object\\.assign\\(ADDON_SCREENS, \\{[^}]*\\b${n}\\b`).test(addons);
const screen = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
const WANT: Record<string, string> = { people: 'CreatorProfile', creators: 'CreatorProfile', posts: 'PostDetail', flicks: 'PostDetail',
  groups: 'GroupInfo', jobs: 'JobDetail', products: 'ProductView', events: 'LiveRoom', businesses: 'CompanyPage', blinks: 'Sparks',
  items: 'ShopProduct', stores: 'ShopStorePage', orders: 'ShopOrder', helpers: 'HomeHelper', hoods: 'TownRoom', services: 'LoopPost' };

for (const [kind, name] of Object.entries(WANT)) {
  test(`${kind} opens ${name} with its id`, () => {
    assert.deepEqual(resultRoute(kind, { id: 'x1' }), { name, params: { id: 'x1' } });
  });
}
test('every screen a result opens is registered in the app', () => {
  assert.match(app, /\.\.\.ADDON_SCREENS/);
  for (const k of OPENS) { const t = resultRoute(k, { id: 'x', name: 'Pune', lat: 18.5, lng: 73.8, tag: 'chai' }, { topicPages: true })!; assert.ok(t, k); assert.ok(registered(t.name), t.name); }
});
test('kinds without one clear screen, and items without an id, open nothing', () => {
  for (const k of ['travel', 'food', 'stays', 'ads', 'offers', 'partnerships', 'nope'])
    assert.equal(resultRoute(k, { id: 'x' }), null, k);
  assert.equal(resultRoute('people', {}), null); assert.equal(resultRoute('people', { id: 7 }), null); assert.equal(resultRoute('people', null), null);
});
test('the search screen opens the route on a press', () => {
  assert.match(screen, /const to = resultRoute\(c, x, feats\)/);
  assert.match(screen, /onPress=\{to \? \(\) => \{ remember\(q\); navigation\.navigate\(to\.name, to\.params\); \} : undefined\}/);
});

test('a place opens TravelPlace with its name and position, and nothing without them', () => {
  assert.deepEqual(resultRoute('places', { name: 'Pune', lat: 18.52, lng: 73.86 }), { name: 'TravelPlace', params: { name: 'Pune', lat: 18.52, lng: 73.86, side: 'glow' } });
  assert.equal(resultRoute('places', { name: 'Pune' }), null);
  assert.equal(resultRoute('places', { name: '', lat: 1, lng: 2 }), null);
  assert.equal(resultRoute('places', { name: 'Pune', lat: '18', lng: 73 }), null);
});
test('an offer opens its business; food and stays open like a place', () => {
  assert.deepEqual(resultRoute('offers', { id: 'a:1', business: { id: 'adv_1' } }), { name: 'CompanyPage', params: { id: 'adv_1' } });
  for (const k of ['travel', 'food', 'stays']) assert.equal(resultRoute(k, { name: 'Pune', lat: 18.5, lng: 73.8 })?.name, 'TravelPlace');
});
test('a hashtag opens its topic page only while topicPages is on', () => {
  assert.deepEqual(resultRoute('hashtags', { tag: '#chai' }, { topicPages: true }), { name: 'TopicPage', params: { tag: 'chai' } });
  assert.equal(resultRoute('hashtags', { tag: 'chai' }), null);
  assert.equal(resultRoute('hashtags', { tag: 'chai' }, { topicPages: 'yes' }), null);
  assert.equal(resultRoute('hashtags', { tag: '#' }, { topicPages: true }), null);
});

test('a place from search opens TravelPlace on the Glow side', () => {
  const travel = readFileSync(new URL('../src/screens/Travel.tsx', import.meta.url), 'utf8');
  assert.equal(resultRoute('places', { name: 'Pune', lat: 1, lng: 2 })!.params.side, 'glow');
  assert.match(travel, /const side: Side = q\.post \|\| q\.side === 'glow' \? 'glow' : 'hush';/);
});
test('a business page hidden since the search says "not available", not an error', () => {
  const pro = readFileSync(new URL('../src/screens/pro/Pro.tsx', import.meta.url), 'utf8');
  assert.match(pro, /setStatus\(typeof e\?\.status === 'number' \? e\.status : null\)/);
  assert.match(pro, /if \(status === 404\) return <Screen><Header title=(?:"Company"|\{\$t\("[^"]+", "Company"\)\}) \/><Card><Text style=\{T\.body\}>\{\$t\('app\.screens\.CompanyPage\.not_available'/);
});
