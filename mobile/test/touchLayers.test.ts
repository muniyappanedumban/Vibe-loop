import { test } from 'node:test'; import assert from 'node:assert/strict';
import { dropAt, frame, hit, moved, overBin, reordered, sized, spread, turn, twisted } from '../src/lib/touchLayers';
import { place } from '../src/lib/placement';
const W = 400, H = 500, N = { w: 100, h: 40 }; const L = (o = {}): any => ({ id: 'a', kind: 'text', value: 'Hi', x: 0.5, y: 0.2, ...o });
test('a first touch keeps it where it is seen: it hangs from its top above the middle and stands on its bottom below', () => {
  const a = sized(L(), N, W, H); assert.equal(a.size, 0.25); let p = place(a, W, H, 0.4); assert.ok(Math.abs(p.cy - p.h / 2 - 0.2 * H) < 0.1);
  const b = sized(L({ y: 0.8 }), N, W, H); p = place(b, W, H, 0.4); assert.ok(Math.abs(p.cy + p.h / 2 - 0.8 * H) < 0.1);
  assert.equal(sized(a, { w: 300, h: 40 }, W, H), a); assert.equal(sized(L(), N, W, H, false).y, 0.2); });
test('it follows the finger, snaps to the middle and never leaves the picture', () => {
  const l = L({ size: 0.25, x: 0.3, y: 0.3 }); let r = moved(l, 40, 25, W, H, 0.4); assert.deepEqual([r.l.x, r.l.y, r.on.x, r.on.y], [0.4, 0.35, null, null]);
  r = moved(l, 77, 0, W, H, 0.4); assert.equal(r.l.x, 0.5); assert.equal(r.on.x, 200); r = moved(l, 9999, -9999, W, H, 0.4); assert.deepEqual([r.l.x, r.l.y], [1, 0]); assert.equal(r.l.anchor, undefined); });
test('two fingers resize and turn within what the server takes', () => {
  const at = (a: number, d: number) => spread([{ pageX: 0, pageY: 0 }, { pageX: d * Math.cos(a), pageY: d * Math.sin(a) }]);
  const r = twisted(L({ size: 0.2 }), at(0, 100), at(Math.PI / 6, 200)); assert.equal(r.scale, 2); assert.equal(r.rot, 30);
  assert.equal(twisted(L(), at(0, 100), at(0, 9000)).scale, 4); assert.equal(twisted(L(), at(0, 100), at(0, 1)).scale, 0.3); assert.equal(turn(93), 90); assert.equal(turn(190), -170); assert.equal(turn(-3), 0); });
test('the top one is taken, a small one is as big as a fingertip, a locked one is left alone', () => {
  const ls = [L({ size: 0.25, y: 0.5 }), L({ id: 'b', size: 0.02, y: 0.5 })], n = { a: N, b: N }; assert.equal(hit(ls, { x: 215, y: 260 }, W, H, n), 1); assert.equal(hit(ls, { x: 215, y: 260 }, W, H, n, ['b']), 0);
  assert.equal(hit(ls, { x: 10, y: 10 }, W, H, n), -1); assert.equal(hit([L({ kind: 'theme' })], { x: 200, y: 100 }, W, H, n), -1); });
test('the bin, the frame and the order', () => {
  assert.ok(overBin({ x: 200, y: 470 }, W, H)); assert.ok(!overBin({ x: 200, y: 300 }, W, H)); assert.deepEqual(frame(1, 380), { w: 380, h: 380 }); const f = frame(0.5, 380); assert.deepEqual(f, { w: 260, h: 520 }); assert.equal(frame(null, 400).w, 400);
  assert.equal(dropAt(0, 160, [100, 100, 100]), 2); assert.equal(dropAt(0, 40, [100, 100, 100]), 0); assert.equal(dropAt(2, -999, [100, 100, 100]), 0); assert.deepEqual(reordered([1, 2, 3], 0, 2), [2, 3, 1]); });
