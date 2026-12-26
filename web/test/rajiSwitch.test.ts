// "... is off in your RAJI settings" is offered in one press on the website too, and what the person asked for then goes on (26 Dec).
import { beforeEach, test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { forgetNo, mayOffer, offerSwitch, turnOnCall } from '../src/rajiSwitch.ts';
beforeEach(forgetNo);
test('only after something the person did, only when the server named a switch', () => {
  assert.equal(mayOffer('POST', '/rji/ads/draft', 403, 'ads'), true);
  for (const [m, p, s, sw] of [['GET', '/rji/ads/overview', 403, 'ads'], ['POST', '/rji/ads/draft', 404, 'ads'], ['POST', '/rji/ads/draft', 403, null], ['POST', '/x', 403, 'a b'], ['PUT', '/rji/settings', 403, 'ads'], ['PUT', '/me/ai', 403, 'all']] as const) assert.equal(mayOffer(m, p, s, sw), false, `${m} ${p} ${s} ${sw}`);
});
test('yes turns on what was named, nothing else', async () => {
  const asked: string[] = [], put: unknown[] = [];
  assert.equal(await offerSwitch('ads', 'Advertising assistant is off in your RAJI settings', async (t, y) => { asked.push(t, y); return true; }, async (p, b) => { put.push([p, b]); }), true);
  assert.deepEqual(asked, ['Advertising assistant is off in your RAJI settings. Turn it on and go on?', 'Turn on']); assert.deepEqual(put, [['/rji/settings', { switches: { ads: true } }]]);
  assert.deepEqual(turnOnCall('all'), { path: '/me/ai', body: { on: true } }); assert.deepEqual(turnOnCall('autoComments,social').body, { switches: { autoComments: true, social: true } });
});
test('"Cancel" is not asked again until the page is opened again; a switch that could not be saved is not taken as on', async () => {
  assert.equal(await offerSwitch('ads', 's', async () => false, async () => { throw new Error('never'); }), false); assert.equal(mayOffer('POST', '/a', 403, 'ads'), false); assert.equal(mayOffer('POST', '/a', 403, 'chat'), true);
  assert.equal(await offerSwitch('chat', 's', async () => true, async () => { throw new Error('no'); }), false);
});
test('the call is sent once more, never a third time, and only for the person who began it', () => {
  const s = readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8');
  assert.match(s, /!opts\.offered && mayOffer\(opts\.method \?\? 'GET', path, res\.status, sw\)/); assert.match(s, /api<T>\(path, \{ \.\.\.opts, offered: true \}, stepUp, retried\)/); assert.match(s, /getToken\(\) === tok \|\| refresh\.rotated\.get\(tok \?\? ''\) === getToken\(\)/);
});
