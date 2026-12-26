// Hangout: where people stand in a group voice call and how loud each one is (features.hangout, OFF).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { EDGE, PLACES, beside, cleanAt, heard, hold, loud, near, nextPlace, sender, standAt, type At } from '../src/chat/hangRules.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('nearer is louder, without a jump; far enough is silent', () => {
  let last = 2; for (let x = 10; x <= 90; x += 2) { const v = loud([10, 50], [x, 50]); assert.ok(v <= last && v >= 0 && v <= 1 && (last > 1 || last - v < 0.12), String(x)); last = v; }
  assert.equal(loud([50, 50], [50, 50]), 1); assert.equal(loud([EDGE.left, 14], [EDGE.right, 86]), 0); assert.equal(near([20, 20], [60, 70]), near([60, 70], [20, 20]));
  assert.deepEqual([1, 0.3, 0.01].map(heard), ['well', 'soft', 'not']);
});
test('a walk to somebody ends beside them, near enough to hear them well, for every place on the floor', () => {
  for (let x = 9; x <= 91; x += 5) for (let y = 14; y <= 86; y += 6) { const p: At = [x, y], b = beside(p); assert.deepEqual(hold(b[0], b[1]), b); assert.equal(heard(loud(b, p)), 'well'); assert.ok(Math.abs(b[0] - x) >= 10); }
});
test('everybody starts at the same place on every phone, apart from each other, and hears somebody', () => {
  const ids = ['c', 'a', 'b', 'f', 'e', 'd']; for (const id of ids) assert.deepEqual(standAt(id, ids), standAt(id, [...ids].reverse()));
  assert.equal(new Set(ids.map(i => standAt(i, ids).join())).size, 6); assert.deepEqual(standAt('a', []), [50, 50]);
  for (const id of ids) assert.ok(Math.max(...ids.filter(x => x !== id).map(x => loud(standAt(id, ids), standAt(x, ids)))) > 0.3);
});
test('a place from another phone: two real numbers, kept on the floor', () => {
  assert.deepEqual(cleanAt([0, 100]), [EDGE.left, EDGE.bottom]); for (const v of [null, [1], ['1', 2], [NaN, 2], [1, 2, 3], '1,2', { 0: 1 }]) assert.equal(cleanAt(v), null);
});
test('walking tells the others at most five times a second, and always the last step', async () => {
  const got: At[] = []; let t = 1000; const s = sender(a => got.push(a), 20, () => t);
  s.put([10, 20]); s.put([11, 20]); s.put([12, 20]); assert.deepEqual(got, [[10, 20]]); await new Promise(r => setTimeout(r, 40)); assert.deepEqual(got, [[10, 20], [12, 20]]);
  s.put([13, 20]); s.stop(); await new Promise(r => setTimeout(r, 40)); assert.equal(got.length, 2);
});
test('five places, one after the other', () => { let p: any = 'night'; const seen = new Set<string>(); for (let i = 0; i < 5; i++) { seen.add(p); p = nextPlace(p); } assert.equal(p, 'night'); assert.equal(seen.size, Object.keys(PLACES).length); });
test('the door on the home: only calls of chats that are not hidden, opened by a tap, nothing joined before', () => {
  const d = src('chat/HangDoor.tsx'); assert.match(d, /vault \? list\.find\(x => shown\(x\.convId\)\) : undefined/); assert.match(d, /hang = useSwitch\('hangout'\), calls = useSwitch\('groupCalls'\); return hang && calls \?/); assert.doesNotMatch(d, /rtSend|setInterval\(ask, [1-9]_/);
  assert.match(src('chat/screens/GroupCall.tsx'), /useState\(prm\.hang === true\)/);
});
test('one call, another view: off = the call as it was, and leaving the floor gives every voice its loudness back', () => {
  const g = src('chat/screens/GroupCall.tsx'); assert.match(g, /const hangOn = useSwitch\('hangout'\) && media === 'audio'/); assert.match(g, /: hung\.current \? 1 : undefined\)/);
  assert.doesNotMatch(src('chat/HangFloor.tsx'), /RTCPeerConnection|rtSend/); assert.match(src('chat/HangFloor.tsx'), /not private/);
});
