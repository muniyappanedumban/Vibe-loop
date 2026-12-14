import { test } from 'node:test';
import assert from 'node:assert/strict';
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';      // CommonJS: the default import works in node and in the app
const { decodeUTF8, encodeBase64 } = naclUtil;
import { canonical, trusted } from '../src/lib/pinRule.ts';

const kp = nacl.sign.keyPair(); const pub = encodeBase64(kp.publicKey); const now = 1_800_000_000_000;
const sign = (b: any) => ({ ...b, sig: encodeBase64(nacl.sign.detached(decodeUTF8(canonical(b)), kp.secretKey)) });
const body = (at: number, on = true) => ({ on, hosts: { 'api.vibeloop.app': ['AAA=', 'BBB='] }, at, until: at + 7 * 86_400_000 });

test('the bytes match the server: sorted keys, no spaces', () => {
  assert.equal(canonical({ until: 2, on: true, hosts: { b: ['x'], a: [] }, at: 1 }), '{"at":1,"hosts":{"a":[],"b":["x"]},"on":true,"until":2}');
});
test('only a signed, fresh and newer answer counts', () => {
  const a = sign(body(now - 1000));
  assert.equal(trusted(a, null, pub, now), true);
  assert.equal(trusted({ ...a, on: false }, null, pub, now), false);                      // changed after signing: a forged "off"
  assert.equal(trusted(a, a, pub, now), false);                                            // not newer than the kept one
  assert.equal(trusted(sign(body(now - 1000, false)), sign(body(now - 5000)), pub, now), true);   // a newer signed "off": the way out
  assert.equal(trusted(sign(body(now - 8 * 86_400_000)), null, pub, now), false);         // past its "until"
  assert.equal(trusted(a, null, '', now), false);                                          // no key built in: never
  assert.equal(trusted({ ...a, sig: null }, null, pub, now), false);
});
