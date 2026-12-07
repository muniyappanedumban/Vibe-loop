// R90 drawing on posts = the server's existing Darkroom drawing (vibeloop2: PUT /posts/{pid}/canvas {drawing}, features.darkroom).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { toServer, fromServer, thin, drawingOn, MAX_STROKES, MAX_NUMS, MAX_TOTAL } from '../src/lib/drawPath';
const line = (n: number, y = 0.5): [number, number][] => Array.from({ length: n }, (_, i) => [i / n, y]);
test('toServer gives exactly the server shape and stays inside every limit', () => {
  const out = toServer([{ pts: [[0, 0], [0.5, 0.5], [1, 1]], color: '#FFD24A', width: 4 }]);
  assert.deepEqual(out, [{ color: '#FFD24A', width: 4, photo: 0, points: [0, 0, 0.5, 0.5, 1, 1] }]);
  const many = toServer(Array.from({ length: 60 }, (_, k) => ({ pts: line(3000, k / 60), color: '#FFFFFF', width: 99 })));
  assert.ok(many.length <= MAX_STROKES); assert.ok(many.every(s => s.points.length <= MAX_NUMS && s.points.length >= 4 && s.width <= 40));
  assert.ok(many.reduce((a, s) => a + s.points.length, 0) <= MAX_TOTAL);   // numbers, not pairs (vibeloop2)
  assert.deepEqual(toServer([{ pts: [[-1, 2], [3, -4]], color: 'red', width: 0 }]), [{ color: '#FFFFFF', width: 1, photo: 0, points: [0, 1, 1, 0] }]);
  assert.deepEqual(toServer([{ pts: [[0.5, 0.5]], color: '#FFFFFF', width: 4 }]), []);   // a dot is not a stroke
});
test('thin keeps the ends and drops near points', () => { assert.deepEqual(thin([[0, 0], [0.001, 0.001], [0.5, 0.5]]), [[0, 0], [0.5, 0.5]]); });
test('fromServer reads post.canvas.drawing for one photo and skips anything malformed', () => {
  const d = [{ color: '#FFFFFF', width: 6, photo: 0, points: [0, 0, 1, 1] }, { color: '#FFFFFF', width: 6, photo: 1, points: [0, 0, 1, 1] },
    { color: 'x', width: 6, points: [0, 0, 1, 1] }, { color: '#FFFFFF', points: [0, 0, 2, 1] }, { color: '#FFFFFF', points: [0, 0, 1] }, null];
  assert.deepEqual(fromServer(d), [{ color: '#FFFFFF', width: 6, pts: [[0, 0], [1, 1]] }]); assert.deepEqual(fromServer('nope'), []);
});
test('switch: the existing features.darkroom === true; Studio saves drawing in the canvas PUT; the feed draws it', () => {
  for (const f of [{}, null, { darkroom: 'true' }, { darkroom: 1 }, { darkroom: true }, { canvasPosts: true }]) assert.equal(drawingOn(f as any), false); assert.equal(drawingOn({ darkroom: true, canvasPosts: true }), true);
  const st = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), so = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(st, /\.\.\.\(drawn\.length \? \{ drawing: drawn \} : \{\}\)/); assert.match(so, /<CanvasDrawing drawing=\{\(p as any\)\.canvas\?\.drawing\} \/>/);
  assert.doesNotMatch(readFileSync(new URL('../src/lib/layers.ts', import.meta.url), 'utf8'), /'draw'/);   // no duplicate sticker kind
});
