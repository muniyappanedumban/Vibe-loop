import assert from 'node:assert/strict'; import test from 'node:test';
import { dayKey, flicksPath, isFuture, movedTo, newCode, parts, readCode } from '../src/lib/chatExtras';
const L = ['a', 'b', 'c', 'd'].map(id => ({ id })), ids = (x: { id: string }[]) => x.map(y => y.id).join('');
test('a picked-up post takes the place it is put on, both ways', () => { assert.equal(ids(movedTo(L, 'a', 'c')), 'bcad'); assert.equal(ids(movedTo(L, 'd', 'a')), 'dabc'); assert.equal(movedTo(L, 'x', 'a'), L); assert.equal(ids(L), 'abcd'); });
test('pieces join to the same text, and too much is refused', () => { const t = 'x'.repeat(25) + 'y'; assert.deepEqual(parts(t, 10)!.map(p => p.length), [10, 10, 6]); assert.equal(parts(t, 10)!.join(''), t); assert.equal(parts(t, 10, 2), null); assert.equal(parts(''), null); });
test('a code is 16 clear letters and reads back however it is typed', () => {
  let n = 0; const c = newCode(k => Uint8Array.from({ length: k }, () => (n = (n * 73 + 41) % 256))); assert.match(c, /^([A-HJKMNP-Z2-9]{4}-){3}[A-HJKMNP-Z2-9]{4}$/);
  assert.equal(readCode(` ${c.toLowerCase().replace(/-/g, ' ')} `), c); assert.equal(readCode('ABCD'), ''); assert.equal(readCode('0000-1111-OOOO-IIII'), '');
});
test('days and feeds', () => { assert.equal(dayKey(2026, 0, 5), '2026-01-05'); assert.equal(isFuture(2026, 11, 16, new Date(2026, 11, 15, 9)), true); assert.equal(isFuture(2026, 11, 15, new Date(2026, 11, 15, 9)), false);
  assert.equal(flicksPath('friends'), '/feed/friends-videos'); assert.equal(flicksPath('fresh', 'a b'), '/feed/v2?mode=fresh&kind=video&cursor=a%20b'); });
