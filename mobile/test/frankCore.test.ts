// L1531 message franking: the commitment proves the text, a swapped text or key is refused, and HMAC matches the server's (Python hmac/sha512).
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { hmacSha512, commitment, frank, unfrank } from '../src/chat/frankCore.ts';

test('HMAC-SHA512 matches the standard one (the server checks with Python hmac)', () => {
  for (const [k, m] of [[new Uint8Array(32).fill(7), 'hello'], [new Uint8Array(200).fill(1), 'नमस्ते 🙏']] as const) {
    const want = createHmac('sha512', Buffer.from(k)).update(Buffer.from(m, 'utf8')).digest('base64');
    assert.equal(Buffer.from(hmacSha512(k, new TextEncoder().encode(m))).toString('base64'), want);
    assert.equal(commitment(k, m), want);
  }
});
test('a franked message opens to its text and key; a changed text or key is refused', () => {
  const { sealed, fc } = frank('meet at 5');
  const u = unfrank(sealed, fc)!; assert.equal(u.text, 'meet at 5'); assert.ok(u.fk);
  const w = JSON.parse(sealed);
  assert.equal(unfrank(JSON.stringify({ ...w, t: 'meet at 6' }), fc), null);
  assert.equal(unfrank(JSON.stringify({ ...w, fk: Buffer.alloc(32, 9).toString('base64') }), fc), null);
  assert.equal(unfrank('plain', fc), null);
});
test('an older message without a commitment opens as before', () => assert.deepEqual(unfrank('hi'), { text: 'hi', fk: null }));
