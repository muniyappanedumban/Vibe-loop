import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canPrice, doneSteps, firstOpen, linesFor, openQuote, providersQuery, showsItems, vegOf, type Line, type Quote } from '../src/catering/rules';

const src = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the booking wizard knows which steps are done, for a caterer and for an event planner', () => {
  const base = { event: 'wedding', day: '2027-02-10', from: '11:00', until: '15:00', pin: '636001', guests: { veg: 120, nonveg: 80 } };
  assert.equal(canPrice({ ...base, menuId: 'm1' }, 'catering'), true);
  assert.equal(canPrice(base, 'catering'), false, 'a caterer needs a menu, a package or custom dishes');
  assert.equal(canPrice({ ...base, items: [{ id: 'i1', qty: 1 }] } as any, 'event_plan'), true, 'a planner needs items, not menus');
  assert.equal(canPrice({ ...base, menuId: 'm1' }, 'event_plan'), false);
  assert.equal(doneSteps({ ...base, from: '15:00', until: '11:00' }, 'catering').when, false, 'the end must be after the start');
  assert.equal(firstOpen({ event: 'wedding' }, 'catering'), 'when');
  assert.equal(firstOpen({}, 'catering'), 'event');
  assert.equal(showsItems('event_plan'), true); assert.equal(showsItems('catering'), false);
  assert.equal(vegOf({ veg: 10, nonveg: 0 }), 'veg'); assert.equal(vegOf({ veg: 0, nonveg: 5 }), 'nonveg'); assert.equal(vegOf({ veg: 1, nonveg: 1 }), 'mixed');
});

test('the Find query carries only what was chosen, place as lat/lng or PIN, and the kind', () => {
  assert.equal(providersQuery({}), '/catering/providers');
  assert.equal(providersQuery({ pin: '636001', kind: 'event_plan', guests: 0 }), '/catering/providers?pin=636001&kind=event_plan');
  const q = providersQuery({ lat: 12.1, lng: 78.2, pin: '636001', veg: 'veg', sort: 'price' });
  assert.ok(q.includes('lat=12.1') && q.includes('lng=78.2') && !q.includes('pin='), 'lat/lng win over the PIN');
  assert.ok(q.includes('veg=veg') && q.includes('sort=price'));
});

test('the customer sees only the lines they pay; the open quote is the last one sent', () => {
  const lines: Line[] = [{ key: 'food', amount: 10000, payer: 'customer', to: 'provider' }, { key: 'commission', amount: 500, payer: 'provider', to: 'loopvib' }] as any;
  assert.equal(linesFor(lines, 'customer').length, 1); assert.equal(linesFor(lines, 'provider').length, 2);
  const qs: Quote[] = [{ v: 1, state: 'sent' }, { v: 2, state: 'declined' }, { v: 3, state: 'sent' }, { v: 4, state: 'accepted' }] as any;
  assert.equal(openQuote(qs)?.v, 3); assert.equal(openQuote([]), null);
});

test('the eight screens are registered, OFF behind shop + catering, with the Explore tile and the store door', () => {
  const extras = src('../src/screens/extras/index.ts'); const sw = src('../src/lib/sectionSwitches.ts'); const me = src('../src/screens/MeSections.tsx'); const kit = src('../src/shop/storeKit.tsx'); const rules = src('../src/engines/pageRules.ts');
  for (const r of ['CateringHome', 'CateringFind', 'CateringProvider', 'CateringBook', 'CateringBooking', 'CateringCompare', 'CateringSetup', 'CateringDesk']) {
    assert.ok(new RegExp(`Object\\.assign\\(ADDON_SCREENS, \\{[^}]*\\b${r}\\b`).test(extras), `${r} is a route`);
    assert.ok(sw.includes(`${r}: ['shop', 'catering']`), `${r} is behind shop + catering`);
  }
  assert.equal((me.match(/route: 'CateringHome', label: 'Food, Catering & Events'/g) ?? []).length, 2, 'the tile sits in both Explore lists');
  assert.ok(kit.includes("to: 'CateringSetup'") && kit.includes("sw: 'catering'"), 'the store has a Catering and events door behind the switch');
  assert.ok(/Catering\|/.test(rules), 'the shop module owns the Catering screens');
  const catering = ['Home', 'Find', 'Provider', 'Book', 'Booking', 'Compare', 'Setup', 'Desk'].map(f => src(`../src/catering/${f}.tsx`)).join('\n');
  assert.ok(!/\b(Zomato|Swiggy|Urban ?Company|WhatsApp|Instagram|Google Maps)\b/i.test(catering), 'no other product’s name on the screens');
  assert.ok(!/inr\(\d/.test(catering), 'no money typed in the app: every amount comes from the server');
});

test('licence badges and the admin footer sit on provider, restaurant and food store pages; set-up lists the papers and opens the Trust vault', () => {
  const prov = src('../src/catering/Provider.tsx'); const store = src('../src/shop/StorePage.tsx'); const setup = src('../src/catering/Setup.tsx'); const kit = src('../src/catering/kit.tsx');
  assert.ok(prov.includes('<LicenceBadges licences={d.licences} />') && prov.includes('<LicenceBadges notice={d.notice} footer />'));
  assert.ok(store.includes('<StoreLicences id={id} />') && store.includes('<StoreLicences id={id} footer />'));
  assert.ok(kit.includes("'/catering/licences/'") || kit.includes('/catering/licences/${e(sid)}'), 'the store page asks GET /catering/licences/{sid}');
  assert.ok(/filter\(l => l\.verified\)/.test(kit), 'only checked licences become badges');
  assert.ok(setup.includes("navigation.navigate('ShopStorePapers', { id: sid })") && setup.includes('paperStateWord(p.state'));
});
