import test from 'node:test'; import assert from 'node:assert/strict';
import { tokenEnds, tokenOver } from '../src/lib/tokenAge.ts';
import { allow, WINDOW_MS } from '../src/theme/reloadGuard.ts';
const tok = (p: object) => `h.${Buffer.from(JSON.stringify(p)).toString('base64url')}.s`;
test('the end time is read from the token', () => {
  assert.equal(tokenEnds(tok({ sub: 'u1', role: 'user', exp: 1765700000, iat: 1765650000 })), 1765700000);
  assert.equal(tokenEnds(tok({ sub: 'பெயர்', exp: 1765700001 })), 1765700001);
  for (const bad of [null, undefined, '', 'abc', 'a.b', tok({ sub: 'u' })]) assert.equal(tokenEnds(bad as any), null);
});
test('ended, or ending in half a minute, counts as over; unreadable counts as good', () => {
  const E = 1765700000, t = tok({ exp: E });
  assert.equal(tokenOver(t, (E - 100) * 1000), false); assert.equal(tokenOver(t, (E - 30) * 1000), true); assert.equal(tokenOver(t, (E + 500) * 1000), true);
  assert.equal(tokenOver('nonsense', 2_000_000), false); assert.equal(tokenOver(null, 2_000_000), false);
});
test('at most two automatic restarts in ten minutes', () => {
  const a = allow([], 1000); assert.deepEqual(a, { ok: true, next: [1000] });
  const b = allow(a.next, 2000); assert.equal(b.ok, true);
  assert.equal(allow(b.next, 3000).ok, false);
  assert.equal(allow(b.next, 2000 + WINDOW_MS).ok, true);      // the first two are old now
  assert.equal(allow('junk', 5).ok, true); assert.equal(allow([9e15], 5).ok, true);      // a time from the future is dropped
});
