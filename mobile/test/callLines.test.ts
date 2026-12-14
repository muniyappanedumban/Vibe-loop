import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { closed, inside, NONE, opened, rang, secondIn, secondOver, swapped } from '../src/lib/callLines';
const A = { incoming: { callId: 'a' } }, b = { callId: 'b', from: { id: 'u2' } };
test('a new call takes the screen; asking for another one while in a call only brings the running call back', () => {
  const s = opened(NONE, A, false); assert.deepEqual(s.lines.map(l => l.key), ['a']);
  const small = { ...s, mini: true }; assert.deepEqual(opened(small, { peer: { id: 'u9' } }, true), s);
  const after = opened(s, { peer: { id: 'u9' } }, false); assert.equal(after.lines.length, 1); assert.notEqual(after.lines[0].key, 'a');      // what was left of an ended call goes
});
test('hold and answer: the second call is in front and answers itself, and the first comes back when it ends', () => {
  let s = rang(opened(NONE, A, false), b); assert.equal(rang(s, { callId: 'c' }).second.callId, 'b');      // a third caller does not push the second away
  s = secondIn(s); assert.deepEqual([s.lines.map(l => l.key), s.second, s.lines[1].params.auto], [['a', 'b'], null, true]);
  s = closed(s, 'b'); assert.deepEqual(s.lines.map(l => l.key), ['a']); assert.equal(closed({ ...s, mini: true }, 'a').mini, false);
});
test('the second caller giving up takes the card away; another call ending does not', () => {
  const s = rang(opened(NONE, A, false), b); assert.equal(secondOver(s, 'a').second.callId, 'b'); assert.equal(secondOver(s, 'b').second, null); assert.equal(secondIn({ ...s, second: null }).lines.length, 1);
});
test('calling again is a fresh call in the same place', () => {
  const s = opened(NONE, { peer: { id: 'u2' } }, false), k = s.lines[0].key, t = swapped(s, k, { peer: { id: 'u2' } }); assert.equal(t.lines.length, 1); assert.notEqual(t.lines[0].key, k);
});
test('a dragged window always rests fully on the screen, on a small phone too', () => {
  for (const [W, H] of [[320, 568], [360, 780], [430, 932], [844, 390]]) for (const [x, y] of [[-500, -500], [9999, 9999], [100, 100]]) {
    const p = inside(x, y, 168, 124, W, H); assert.ok(p.x >= 0 && p.x + 168 <= W && p.y >= 0 && p.y + 124 <= H, `${W}x${H}`);
  }
});
test('the phone never says who it speaks to, and a switched-off part leaves calls as they were', () => {
  const s = readFileSync('src/chat/screens/Parity.tsx', 'utf8');
  assert.match(s, /rtSend\(\{ type: 'call\.waiting', callId: ev\.callId \}\)/); assert.match(s, /if \(!partOn\('callWaiting'\)/); assert.match(s, /else nav\.navigate\('Call', \{ incoming: ev \}\)/);
  for (const f of ['src/chat/screens/Parity.tsx', 'src/chat/screens/GroupCall.tsx', 'src/components/SwipeToAnswer.tsx']) assert.ok(!readFileSync(f, 'utf8').includes('#1DB954'), f);
});
