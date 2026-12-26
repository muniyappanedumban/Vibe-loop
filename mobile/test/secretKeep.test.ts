import { test } from 'node:test';
import assert from 'node:assert/strict';
import { keepHere, toTell, type Held } from '../src/lib/secretKeep.ts';
const m = (n: number, x: Partial<Held> = {}): Held => ({ id: `m${n}`, at: n, from: 'you', kind: 'text', ...x }); const ids = (l: Held[]) => l.map(x => x.id);
test('an ordinary chat is left alone, the very same list', () => { const now = [m(2)]; assert.equal(keepHere([m(1), m(2)], now, null), now); });
test('a text the server let go stays in its place; the sender sees that it arrived', () => {
  const was = [m(1), m(2, { from: 'me', status: 'sent' }), m(3)]; const l = keepHere(was, [m(3), m(4)], 1); assert.deepEqual(ids(l), ['m1', 'm2', 'm3', 'm4']); assert.equal(l[1].status, 'delivered'); assert.ok(l[0].onPhone && l[1].onPhone && !l[2].onPhone);
  assert.equal(keepHere(l, l.slice(2), 1), l);                                                             // nothing new: nothing is drawn again
  assert.deepEqual(ids(keepHere(l, [m(4)], null)), ['m1', 'm2', 'm4']);                                    // the secret chat is over: what was kept stays
});
test('older ones, deleted ones, photos and those whose time is over do not come back', () => { const l = keepHere([m(1), m(5, { deleted: true }), m(6, { attachment: { url: 'x' } }), m(7, { media: [{}] }), m(8, { onPhone: true, expiresAt: 50 }), m(9)], [m(10)], 3, 60); assert.deepEqual(ids(l), ['m9', 'm10']); });
test('told: only texts of the other one since it is secret, each until it is kept here', () => { assert.deepEqual(toTell([m(1), m(4), m(5, { from: 'me' }), m(6, { kind: 'system' }), m(7, { attachment: {} }), m(8, { onPhone: true }), m(9)], 3), ['m4', 'm9']); });
