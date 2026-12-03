// EM-24-013 encryption validation for today's Hush 1:1 scheme (mobile/src/chat/e2ee.ts, wire format v2):
// tweetnacl box (Curve25519 + XSalsa20-Poly1305), one random 24-byte nonce per message, one box per recipient device.
// Checks the properties the app relies on, with the same library and parameters:
//   1. every recipient device opens its own box; 2. a device not addressed can't open any box;
//   3. any change to the ciphertext, nonce or claimed sender key is rejected (authenticated encryption);
//   4. nonces don't repeat (10,000 messages); 5. Unicode (Tamil/Hindi/emoji) round-trips exactly;
//   6. the app source still uses random nonces and checks the sender key against trusted keys before opening.
// Usage (from mobile/): node scripts/e2ee-check.mjs
import nacl from 'tweetnacl';
import util from 'tweetnacl-util';
import { readFileSync } from 'node:fs';
const { encodeBase64: b64, decodeBase64: unb64, decodeUTF8: utf8, encodeUTF8: fromUtf8 } = util;
let fail = 0; const ok = (c, m) => { console.log(`${c ? '✓' : '✗'} ${m}`); if (!c) fail++; };

const alice = nacl.box.keyPair(), aliceTablet = nacl.box.keyPair(), bob = nacl.box.keyPair(), bobLaptop = nacl.box.keyPair(), eve = nacl.box.keyPair();
function seal(sender, recipients, text) {           // same construction as encryptFor()
  const nonce = nacl.randomBytes(nacl.box.nonceLength); const msg = utf8(text); const boxes = {};
  for (const pk of recipients) boxes[b64(pk)] = b64(nacl.box(msg, nonce, pk, sender.secretKey));
  return { v: 2, nonce: b64(nonce), boxes, senderKey: b64(sender.publicKey) };
}
function open(enc, me, trusted) {                   // same rule as decrypt(): only trusted sender keys
  const box = enc.boxes[b64(me.publicKey)]; if (!box) return null;
  if (!trusted.has(enc.senderKey)) return null;
  const out = nacl.box.open(unb64(box), unb64(enc.nonce), unb64(enc.senderKey), me.secretKey);
  return out ? fromUtf8(out) : null;
}
const text = 'வணக்கம் Riya — नमस्ते 👋 meet at 7?';
const enc = seal(alice, [alice.publicKey, aliceTablet.publicKey, bob.publicKey, bobLaptop.publicKey], text);
const fromAlice = new Set([b64(alice.publicKey)]);
ok([bob, bobLaptop, alice, aliceTablet].every(d => open(enc, d, fromAlice) === text), 'every addressed device (2 people x 2 devices) opens its own box; Tamil/Hindi/emoji round-trip exactly');
ok(open(enc, eve, fromAlice) === null && Object.values(enc.boxes).every(bx => nacl.box.open(unb64(bx), unb64(enc.nonce), alice.publicKey, eve.secretKey) === null), 'a device that was not addressed cannot open any box');
const flip = s => { const a = unb64(s); a[a.length - 1] ^= 1; return b64(a); };
const k = b64(bob.publicKey);
ok(open({ ...enc, boxes: { ...enc.boxes, [k]: flip(enc.boxes[k]) } }, bob, fromAlice) === null, 'a changed ciphertext is rejected');
ok(open({ ...enc, nonce: flip(enc.nonce) }, bob, fromAlice) === null, 'a changed nonce is rejected');
const forged = seal(eve, [bob.publicKey], 'send OTP pls');
ok(open(forged, bob, fromAlice) === null, 'a message from a key the sender never published is rejected (trusted-key check)');
ok(open({ ...enc, senderKey: b64(eve.publicKey) }, bob, new Set([b64(eve.publicKey)])) === null, 'swapping the claimed sender key breaks authentication');
const seen = new Set(); let dup = false;
for (let i = 0; i < 10000; i++) { const n = seal(alice, [bob.publicKey], 'x').nonce; if (seen.has(n)) dup = true; seen.add(n); }
ok(!dup, 'no nonce repeats across 10,000 messages');
const src = readFileSync('src/chat/e2ee.ts', 'utf8');
ok(/nacl\.randomBytes\(nacl\.box\.nonceLength\)/.test(src) && !/new Uint8Array\(24\)/.test(src), 'app source: random nonce per message');
ok(/trusted\(/.test(src) && /senderKey !== myPk && !\(await trusted/.test(src), 'app source: sender key checked against trusted keys before opening');
console.log(fail ? `${fail} check(s) failed` : 'all encryption checks passed'); process.exit(fail ? 1 : 0);
