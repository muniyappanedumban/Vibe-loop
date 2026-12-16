import test from 'node:test';
import assert from 'node:assert/strict';
import { widgetOffer, widgetShows } from '../src/lib/homeWidgetRules';
import { parseIncoming } from '../src/lib/incoming';
const words = { talks: 'Messages', alerts: 'Alerts', post: 'New post' };
const base = { online: true, locked: false, talks: 3, alerts: 120, when: '8:24', words };
test('two numbers and a time, never more', () => {
  assert.deepEqual(widgetShows(base), { talks: '3', talksLabel: 'Messages', alerts: '99+', alertsLabel: 'Alerts', when: '8:24', postLabel: 'New post' });
  assert.equal(widgetShows({ ...base, online: false }), null);
  assert.deepEqual(widgetShows({ ...base, locked: true }), { postLabel: 'New post' });      // App Lock: no numbers
  assert.equal('talks' in widgetShows({ ...base, talks: null })!, false);
});
test('a placed widget is taken away only by settings read after this sign-in', () => {
  assert.equal(widgetOffer({ online: true, on: false, loadedAt: null, since: 5 }), 'wait'); assert.equal(widgetOffer({ online: true, on: false, loadedAt: 4, since: 5 }), 'wait');
  assert.equal(widgetOffer({ online: false, on: false, loadedAt: 9, since: 5 }), 'wait'); assert.equal(widgetOffer({ online: true, on: false, loadedAt: 9, since: 5 }), 'remove');
  assert.equal(widgetOffer({ online: true, on: true, loadedAt: 9, since: 5 }), 'allow');
});
test('a tap opens one of three pages and carries nothing', () => {
  for (const [to, route] of [['talks', 'Chats'], ['alerts', 'Notifications'], ['post', 'NewPost']]) assert.deepEqual(parseIncoming(`loopvib://open/FromWidget?to=${to}&id=x`), { kind: 'open', target: { route, params: {} } });
  for (const q of ['', '?to=', '?to=Payout', '?to=constructor']) assert.equal(parseIncoming('loopvib://open/FromWidget' + q), null);
});
