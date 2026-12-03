import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addOptions, added, passkeyError, toBytes, toText, useOptions, used } from '../src/lib/passkeyWire.ts';
test('base64url like the server writes it, for every length', () => {
  for (let n = 0; n < 70; n++) { const b = Uint8Array.from({ length: n }, (_, i) => (i * 37 + n * 11) & 255); const t = toText(b); assert.equal(t, Buffer.from(b).toString('base64url')); assert.deepEqual([...toBytes(t)], [...b]); }
  assert.throws(() => toBytes('a+b/'));
});
test('the browser gets bytes, the server gets text', () => {
  const o: any = addOptions({ challenge: 'AQID', user: { id: 'BAU', name: '@a' }, rp: { id: 'x' }, excludeCredentials: [{ type: 'public-key', id: 'Bg' }] }).publicKey;
  assert.deepEqual([...o.challenge], [1, 2, 3]); assert.deepEqual([...o.user.id], [4, 5]); assert.deepEqual([...o.excludeCredentials[0].id], [6]); assert.equal(o.rp.id, 'x');
  assert.deepEqual([...(useOptions({ challenge: 'AQID', allowCredentials: [] }) as any).publicKey.challenge], [1, 2, 3]);
  const b = Uint8Array.of(1, 2, 3).buffer;
  assert.deepEqual(added('  ', { response: { clientDataJSON: b, attestationObject: b } }), { name: 'Passkey', clientDataJSON: 'AQID', attestationObject: 'AQID' });
  assert.deepEqual(used({ rawId: b, response: { userHandle: null, clientDataJSON: b, authenticatorData: b, signature: b } }), { id: 'AQID', userHandle: '', clientDataJSON: 'AQID', authenticatorData: 'AQID', signature: 'AQID' });
});
test('closing the browser window is no error', () => { assert.equal(passkeyError({ name: 'NotAllowedError', message: 'x' }), null); assert.match(passkeyError({ name: 'InvalidStateError' })!, /already/); assert.equal(passkeyError({ message: 'Too many tries' }), 'Too many tries'); });
