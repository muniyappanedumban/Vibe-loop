// L1514 sealed sender: only the recipient opens the envelope; a forged, expired or mismatched certificate is dropped.
import test from 'node:test';
import assert from 'node:assert/strict';
import nacl from 'tweetnacl';
import { sealEnvelope, openEnvelope } from '../src/chat/sealedSenderCore.ts';

const b64 = (u: Uint8Array) => Buffer.from(u).toString('base64');
const server = nacl.sign.keyPair(), bob = nacl.box.keyPair(), eve = nacl.box.keyPair(), alice = nacl.box.keyPair();
const cert = (key: string, exp: number, signer = server) => { const raw = new TextEncoder().encode(JSON.stringify({ sender: 'usr_alice', key, exp })); return { cert: b64(raw), sig: b64(nacl.sign.detached(raw, signer.secretKey)) }; };
const now = 1_000_000;

test('the recipient opens it and learns the certified sender; nobody else can open it', () => {
  const env = sealEnvelope(bob.publicKey, { v: 1, ...cert(b64(alice.publicKey), now + 60), enc: { senderKey: b64(alice.publicKey), boxes: {} } });
  const got = openEnvelope(bob.secretKey, env, b64(server.publicKey), now)!; assert.equal(got.cert.sender, 'usr_alice');
  assert.equal(openEnvelope(eve.secretKey, env, b64(server.publicKey), now), null);
  assert.doesNotMatch(Buffer.from(env, 'base64').toString('latin1'), /usr_alice/);
});
test('a forged, expired or other-key certificate is dropped', () => {
  const k = b64(alice.publicKey), open = (c: any, sk = k) => openEnvelope(bob.secretKey, sealEnvelope(bob.publicKey, { v: 1, ...c, enc: { senderKey: sk } }), b64(server.publicKey), now);
  assert.equal(open(cert(k, now + 60, nacl.sign.keyPair())), null);
  assert.equal(open(cert(k, now - 1)), null);
  assert.equal(open(cert(k, now + 60), b64(eve.publicKey)), null);
  assert.ok(open(cert(k, now + 60)));
});

test('L541: the sealed-sender glue uses the shared key storage (works in the browser), and delivery sends no sign-in', async () => {
  const { readFileSync } = await import('node:fs');
  const s = readFileSync(new URL('../src/chat/sealedSender.ts', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /expo-secure-store|SecureStore\./); assert.match(s, /secretStore/);
  const d = s.slice(s.indexOf('/sealed-sender/deliver/')); assert.doesNotMatch(d.slice(0, 400), /Authorization/); assert.match(d.slice(0, 400), /credentials: 'omit'/);
  assert.match(readFileSync(new URL('../../backend/app/main.py', import.meta.url), 'utf8'), /"X-Access-Key"/);
});
