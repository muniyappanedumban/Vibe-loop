import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { GATEWAYS, keysBody, stateOf } from '../src/payReady.ts';

test('the card offers exactly the key names the server stores', () => {
  const py = fs.readFileSync(new URL('../../backend/app/routes_integrations.py', import.meta.url), 'utf8');
  for (const [name, s] of Object.entries(GATEWAYS)) {
    const m = py.match(new RegExp(`"${name}": \\((\\[[^\\]]*\\]), (\\[[^\\]]*\\]), (\\[[^\\]]*\\])\\)`))!; assert.ok(m, name);
    const [plain, secret, need] = m.slice(1).map(x => JSON.parse(x) as string[]);
    for (const [k, , hidden] of s.fields) assert.ok((hidden ? secret : plain).includes(k), `${name}.${k}`);
    assert.deepEqual([...s.needs].sort(), [...need].sort()); assert.ok(s.needs.every(k => s.fields.some(f => f[0] === k)));
  }
});
test('empty fields keep what is saved, and the mode follows the keys', () => {
  assert.equal(keysBody('cashfree', { appId: ' ' }, false), null);
  assert.deepEqual(keysBody('cashfree', { appId: ' a ', secretKey: '' }, false), { appId: 'a', mode: 'live' });
  assert.equal(keysBody('razorpay', { keyId: 'rzp_test_1' }, false)!.mode, 'test');
  assert.equal(keysBody('payu', { salt: 'x' }, true)!.mode, 'test');
});
test('a line for each state', () => {
  const g = { name: 'x', set: true, webhookSet: false, mode: 'live', source: 'admin', on: true, active: false, first: false, newKeys: false, missing: [] };
  assert.equal(stateOf(g), '· keys saved'); assert.equal(stateOf({ ...g, newKeys: true }), '· new keys'); assert.equal(stateOf({ ...g, active: true, first: true }), '· on'); assert.equal(stateOf({ ...g, set: false }), '');
});
