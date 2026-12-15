import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accessProblem, accessTicket, apiMoves, callName, callResult, devLooks, devPart, devOn, devSections, onDevSite, openRequest, pickLook, tryProblem } from '../src/devModel.ts';

test('the developer page is OFF unless bizApi is true', () => {
  assert.equal(devOn(undefined), false); assert.equal(devOn({ bizApi: 'yes' }), false); assert.equal(devOn({ bizApi: true }), true);
});
test('Try it shows only while the sandbox part is on', () => {
  assert.ok(!devSections({}).some(([id]) => id === 'try'));
  assert.ok(devSections({ bizApiSandbox: true }).some(([id]) => id === 'try'));
});
test('the playground refuses live keys and empty fields', () => {
  assert.match(tryProblem('lvb_live_abc', 'u1', 'hi')!, /test key/);
  assert.equal(tryProblem('', 'u1', 'hi'), 'Paste a key.');
  assert.equal(tryProblem('lvb_test_abc', ' ', 'hi'), 'Write the customer ID.');
  assert.equal(tryProblem('lvb_test_abc', 'u1', 'hi'), null);
});

test('point 67: its own site at #/developers, and at / on a developers address only', () => {
  assert.ok(onDevSite('/developers', 'localhost')); assert.ok(onDevSite('/', 'developers.example.in'));
  assert.ok(!onDevSite('/', 'ads.example.in')); assert.ok(!onDevSite('/campaigns', 'developers.example.in')); assert.ok(!onDevSite('/developersx', 'localhost'));
});
test('point 69: only the looks the admin allows can be chosen', () => {
  assert.deepEqual(devLooks({ features: {} }), []); assert.deepEqual(devLooks({ features: { skyline: true } }), ['light', 'dark']);
  const all = { features: { skyline: true }, appearance: { modes: { social: ['glass', 'dark', 'light'] } } };
  assert.deepEqual(devLooks(all), ['light', 'dark', 'glass']); assert.equal(pickLook(all, 'glass'), 'glass'); assert.equal(pickLook({ features: { skyline: true } }, 'glass'), null); assert.equal(pickLook(all, null), null);
});
test('point 68: the request says who and why', () => {
  assert.ok(accessProblem(' hi ')); assert.equal(accessProblem('Order updates'), null); assert.match(accessTicket('Asha Stores', ' Order updates ').details, /^Asha Stores .*Order updates$/);
});
test('point 68: an open request is found again, a closed one is not', () => {
  const d = accessTicket('Asha Stores', 'Order updates').details;
  assert.equal(openRequest([{ id: 'a', details: 'Other', status: 'open' }, { id: 'b', details: d, status: 'open' }]), 'b');
  assert.equal(openRequest([{ id: 'b', details: d, status: 'resolved' }]), undefined); assert.equal(openRequest(null), undefined);
});
test('parts, log words and wallet lines', () => {
  assert.equal(devPart('/developers', {}), ''); assert.equal(devPart('/developers/logs', {}), 'logs'); assert.equal(devPart('/developers/try', {}), ''); assert.equal(devPart('/developers/nope', {}), '');
  assert.equal(callName('POST /business-api/messages'), 'Send a message'); assert.equal(callName('toString'), 'toString');
  assert.deepEqual(callResult({ status: 200, why: '' }), { ok: true, text: '200 Done' }); assert.match(callResult({ status: 403, why: 'not_allowed' }).text, /pressed Stop/); assert.equal(callResult({ status: 401, why: 'Key not valid' }).text, '401 Key not valid');
  assert.deepEqual(apiMoves([{ kind: 'topup' }, { kind: 'bizapi' }]), [{ kind: 'bizapi' }]); assert.deepEqual(apiMoves(undefined), []);
});
