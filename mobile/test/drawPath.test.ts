// R90 drawing on posts (features.postDrawing, OFF; contract agreed with vibeloop2, 2 Dec).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { encode, decode, drawOk, thin, drawingOn, MAX_CHARS, MAX_STROKES } from '../src/lib/drawPath';
import { shownLayers, shownDraws } from '../src/lib/layers';
const line = (n: number, y = 0.5): [number, number][] => Array.from({ length: n }, (_, i) => [i / n, y]);
test('encode/decode round trip on the 0..1000 grid; output always passes the server rule', () => {
  const v = encode([[[0, 0], [0.5, 0.5], [1, 1]]]); assert.equal(v, 'M0,0L500,500L1000,1000'); assert.ok(drawOk(v));
  assert.deepEqual(decode(v), [[[0, 0], [0.5, 0.5], [1, 1]]]);
  const big = encode(Array.from({ length: 9 }, (_, k) => line(2000, k / 9))); assert.ok(drawOk(big)); assert.ok(big.length <= MAX_CHARS); assert.ok(big.split('|').length <= MAX_STROKES);
});
test('thin drops near points and keeps the ends; out-of-range input is clamped', () => {
  assert.deepEqual(thin([[0, 0], [1, 1], [2, 2], [100, 100]]), [[0, 0], [100, 100]]);
  assert.equal(encode([[[-1, 2], [3, -4]]]), 'M0,1000L1000,0');
});
test('malformed values are refused and draw nothing', () => {
  for (const v of ['', 'M1,2|', 'M1,2L3', 'M1001,2', 'L1,2', 'M1,2;rm', 'x'.repeat(10), null, 5]) { assert.equal(drawOk(v), false); assert.deepEqual(decode(v), []); }
});
test('switch: postDrawing === true only; when off no drawing is shown, other layers unchanged', () => {
  for (const f of [{}, null, { postDrawing: 'true' }, { postDrawing: 1 }]) assert.equal(drawingOn(f as any), false);
  const list = [{ kind: 'text', value: 'hi', x: 0.5, y: 0.5 }, { kind: 'draw', value: 'M0,0L10,10', x: 0, y: 0 }, { kind: 'draw', value: 'bad', x: 0, y: 0 }];
  assert.deepEqual(shownLayers(list, 0, true).map(l => l.kind), ['text']);         // plain layers never include drawings
  assert.deepEqual(shownDraws(list, 0, false), []); assert.deepEqual(shownDraws(list, 0, true).map(l => l.value), ['M0,0L10,10']);
  const ct = readFileSync(new URL('../src/components/CanvasText.tsx', import.meta.url), 'utf8'); assert.match(ct, /shownDraws\(stickers, photo, looksOn && drawOn\)/);   // lookRecipes AND postDrawing
  const ed = readFileSync(new URL('../src/components/LayerEditor.tsx', import.meta.url), 'utf8'); assert.match(ed, /drawingOn\(c\.cfg\.features as any\)/); assert.match(ed, /\{drawOn \? </);
});
