// The shapes of the chats in the LoopVib look (chat/loopRoom.ts): off changes nothing, on leaves no style out, and what the look moves keeps its way to every action.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { bigFaces, LOOP_CALL, LOOP_ROW, ON_SUN, roomShapes, SUN } from '../src/chat/loopRoom.ts';

const read = (f: string) => fs.readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
const base = { bub: { paddingHorizontal: 14, borderRadius: 20, maxWidth: 5 }, them: { borderBottomLeftRadius: 6, borderWidth: 1 }, sheet: { left: 10 } };
test('look off: the very same styles; on: the pattern corners, and nothing lost', () => {
  assert.equal(roomShapes(base, false), base);
  const on = roomShapes(base, true); assert.deepEqual(Object.keys(on), Object.keys(base));
  assert.equal(on.bub.borderRadius, 24); assert.equal(on.bub.maxWidth, 5); assert.equal(on.them.borderBottomLeftRadius, 8); assert.equal(on.them.borderWidth, 1); assert.deepEqual(on.sheet, base.sheet);
});
test('large faces only over a list that is longer than they are', () => { assert.deepEqual([0, 1, 3, 4, 40].map(bigFaces), [0, 0, 0, 3, 3]); });
test('words on the sun badge read, rows and keys are large enough to touch', () => {
  const lum = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
  const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  assert.ok(ratio(SUN, ON_SUN) >= 4.5); assert.ok(ratio(LOOP_CALL.end, '#FFFFFF') >= 4.5); assert.ok(LOOP_ROW.minHeight >= 76); assert.ok(LOOP_CALL.key.width >= 44);
});
test('the time in a bubble still opens the actions or tries again, and one live place can be stopped alone', () => {
  const room = read('chat/screens/Chats.tsx'), live = read('chat/LiveLocation.tsx');
  assert.match(room, /metaGo = again \? \(\) => retrySend\(msg\.id\) : v2 && ownControls && onLong \? onLong : undefined/); assert.ok(room.indexOf('const metaGo') < room.indexOf('const inMeta'));
  assert.match(live, /live-location\/\$\{encodeURIComponent\(id\)\}\/stop/); assert.match(live, /shown\(s\.convId\) \?/);   // a hidden chat is never named there
});
