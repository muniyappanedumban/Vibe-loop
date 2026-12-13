import { test } from 'node:test'; import assert from 'node:assert/strict';
import { dropAt, fitted, frame, HINT, hit, isHint, measured, reworded, moved, overBin, reordered, sized, spread, turn, twisted } from '../src/lib/touchLayers';
import { postedLayers } from '../src/lib/layers';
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
test('on a low photo the bin stands under it, so text can go anywhere on the photo', () => {
  assert.ok(!overBin({ x: 200, y: 158 }, W, 241)); assert.ok(!overBin({ x: 200, y: 240 }, W, 241)); assert.ok(overBin({ x: 200, y: 270 }, W, 241)); assert.ok(!overBin({ x: 60, y: 270 }, W, 241)); });
test('text never runs off the photo: smaller until it fits, then moved in; a sticker may hang over the edge', () => {
  const inside = (l: any, a: number) => { const p = place(l, W, H, a), t = (p.rot * Math.PI) / 180, w = p.w * Math.abs(Math.cos(t)) + p.h * Math.abs(Math.sin(t)), h = p.w * Math.abs(Math.sin(t)) + p.h * Math.abs(Math.cos(t)); return p.cx - w / 2 > -1 && p.cx + w / 2 < W + 1 && p.cy - h / 2 > -1 && p.cy + h / 2 < H + 1; };
  for (const o of [{ scale: 4 }, { scale: 2, x: 0.95 }, { x: 0, y: 1 }, { scale: 3, rot: 90 }, { scale: 4, rot: 45, y: 0 }]) assert.ok(inside(fitted(L({ size: 0.6, ...o }), W, H, 0.2), 0.2), JSON.stringify(o));
  const ok = L({ size: 0.25, scale: 1.2 }); assert.equal(fitted(ok, W, H, 0.4), ok); const e = L({ kind: 'emoji', size: 0.5, scale: 4 }); assert.equal(fitted(e, W, H, 1), e); });
test('a text nobody typed in is a hint: never posted', () => {
  const h = L({ value: 'Your text' + HINT }); assert.ok(isHint(h)); assert.ok(!isHint(L({ value: 'Your text' }))); assert.deepEqual(postedLayers([h, L()]).map(x => x.value), ['Hi']); });
test('words typed on the first text, before or after its hint is measured, get their own size; the page drawn anew changes nothing', () => {
  const hint = 'Your text' + HINT, big = { w: 120, h: 40 }, small = { w: 20, h: 40 }, l = L({ value: hint });
  const early = reworded(l, 'H'); assert.equal(measured(early, big, hint, W, H), null); assert.equal(measured(early, small, 'H', W, H)!.size, 0.05);      // the hint's size never lands on H
  const a = measured(l, big, hint, W, H)!; assert.equal(a.size, 0.3); const b = measured(reworded(a, 'H'), small, 'H', W, H)!; assert.deepEqual([b.size, b.x, b.y], [0.05, a.x, a.y]); assert.equal(measured(b, small, 'H', W, H), null);
  const old = L({ size: 0.3 }); assert.equal(measured(old, small, 'Hi', W, H), null); assert.equal(measured(reworded(reworded(old, 'H'), 'He'), small, 'He', W, H)!.size, 0.05); });
