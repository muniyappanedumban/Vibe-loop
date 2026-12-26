// "... is off in your RAJI settings" is offered in one tap, and what the person asked for then goes on (26 Dec).
import { beforeEach, test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { forgetLater, mayOffer, offer, turnOn } from '../src/lib/rajiSwitch.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8'); const x = { method: 'POST', path: '/ads/taglines/ideas', status: 403, sw: 'ads', who: 'a1' }; const en = (_: string, t: string) => t;
beforeEach(forgetLater);
test('only after something the person did, only when the server named the switch', () => {
  assert.equal(mayOffer(x), true); assert.equal(mayOffer({ ...x, method: 'GET' }), false, 'a page that loads asks nothing'); assert.equal(mayOffer({ ...x, status: 404 }), false); assert.equal(mayOffer({ ...x, sw: null }), false); assert.equal(mayOffer({ ...x, sw: 'ads; x' }), false);
  for (const path of ['/rji/call/c1/words', '/rji/settings', '/me/ai']) assert.equal(mayOffer({ ...x, path }), false, path);
});
test('yes turns on that one switch; "all" is the switch of the whole account', async () => {
  const seen: any[] = []; const call = async (...a: any[]) => { seen.push(a); return {}; };
  assert.equal(await offer('ads', 'Advertising assistant is off in your RAJI settings', 'a1', async () => true, call, en), true); assert.deepEqual(seen, [['PUT', '/rji/settings', { switches: { ads: true } }]]);
  await turnOn(call, 'all'); assert.deepEqual(seen[1], ['PUT', '/me/ai', { on: true }]);
  await turnOn(call, 'autoComments,social'); assert.deepEqual(seen[2], ['PUT', '/rji/settings', { switches: { autoComments: true, social: true } }], 'two that stop the same thing: one yes'); assert.equal(mayOffer({ ...x, sw: 'autoComments,social' }), true); assert.equal(mayOffer({ ...x, sw: 'a b' }), false); assert.equal(mayOffer(x), true);
});
test('"Not now" holds for this person until the app is opened again; another account is asked for itself; one question at a time', async () => {
  let call = 0; const c = async () => { call++; }; assert.equal(await offer('ads', 's', 'a1', async () => false, c, en), false); assert.equal(call, 0); assert.equal(mayOffer(x), false); assert.equal(mayOffer({ ...x, who: 'a2' }), true); assert.equal(mayOffer({ ...x, sw: 'chat' }), true);
  let go: (v: boolean) => void = () => {}; const first = offer('chat', 's', 'a1', () => new Promise(r => { go = r; }), c, en); assert.equal(await offer('voice', 's', 'a1', async () => true, c, en), false); go(true); assert.equal(await first, true);
});
test('a switch that could not be saved is not taken as on', async () => { assert.equal(await offer('ads', 's', 'a1', async () => true, async () => { throw new Error('no'); }, en), false); });
test('the app asks once in a request and then sends the same request again; RAJI’s pages have the switch beside the words', () => {
  const s = src('lib/api.ts'); assert.match(s, /asked < 9 \? r\.headers\?\.get\?\.\('x-raji-switch'\)/); assert.match(s, /if \(on\) return send<T>\(method, path, body, timeoutMs, stepUp, retried, extra, 9\)/);
  const a = src('screens/RjiAi.tsx'); for (const sw of ["'microphone'", "'all'"]) assert.ok(a.includes(`turnOn(call, ${sw})`), sw); for (const sw of ['ads', 'accountChecks']) assert.ok(a.includes(`<TurnOnHere sw="${sw}"`), sw); assert.match(src('screens/RjiMore.tsx'), /turnOn\(call, 'phone'\)\.then\(load\)/);
  assert.match(a, /useFocusEffect\(React\.useCallback\(loadSt, \[on\]\)\)/);
});
