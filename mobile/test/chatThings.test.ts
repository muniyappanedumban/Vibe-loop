import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isThing, thingPage, thingState, thingWords, type Thing } from '../src/lib/chatThings.ts';
const t = (o: Partial<Thing>): Thing => ({ kind: 'booking', title: 'x', ...o });
test('a tap opens my own thing, and for others only what is open to them', () => {
  assert.deepEqual(thingPage(t({ mine: true, id: 'b1', store: 's1' })), { name: 'ShopBookings', params: { id: 'b1' } });
  assert.deepEqual(thingPage(t({ mine: true, id: 'b1', home: true })), { name: 'HomeBooking', params: { id: 'b1' } });
  assert.deepEqual(thingPage(t({ store: 's1' })), { name: 'ShopStorePage', params: { id: 's1', door: 'chat' } });
  for (const kind of ['order', 'ride', 'ticket', 'parcel'] as const) assert.equal(thingPage(t({ kind })), null);
  assert.equal(thingPage(t({ kind: 'offer', store: 's1', gone: true })), null);
  assert.deepEqual(thingPage(t({ kind: 'event', hood: 't1' })), { name: 'HoodEvents', params: { id: 't1' } });
});
test('my parcel opens its page, and every parcel state of the server has words', () => {
  assert.deepEqual(thingPage(t({ kind: 'parcel', mine: true, id: 'pc1' })), { name: 'ShopParcel', params: { id: 'pc1' } });
  const py = readFileSync(new URL('../../backend/app/shop_parcels.py', import.meta.url), 'utf8'); const states = [...py.match(/^STATES = \{(.*)\}$/m)![1].matchAll(/"(\w+)": "/g)].map(m => m[1]);
  assert.equal(states.length, 7); for (const s of states) assert.ok(thingState('parcel', s), s);
});
test('a state is said in words, an unknown one not at all', () => {
  assert.equal(thingState('order', 'picked_up')?.en, 'On the way'); assert.equal(thingState('order', 'new_one'), null); assert.equal(thingState('event', 'yes'), null);
});
test('every order state of the server has words, and every word is in the list of app words', () => {
  const py = readFileSync(new URL('../../backend/app/shop_orders.py', import.meta.url), 'utf8'); const states = new Set([...py.matchAll(/\("(\w+)", "(\w+)"\): "/g)].flatMap(m => [m[1], m[2]]));
  assert.ok(states.size > 4); for (const s of states) assert.ok(thingState('order', s), s);
  const app = JSON.parse(readFileSync(new URL('../../backend/app/i18n_packs/_app_strings.json', import.meta.url), 'utf8')); for (const [k, en] of Object.entries(thingWords())) assert.equal(app['app.chat.Things.' + k], en, k);
});
test('only a card of this kind is taken for one', () => { assert.ok(isThing({ type: 'thing', kind: 'ride', title: '' })); assert.ok(!isThing({ type: 'post' })); assert.ok(!isThing({ type: 'thing', kind: 'other' })); });
