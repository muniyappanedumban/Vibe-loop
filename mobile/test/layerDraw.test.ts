// R187 DRAW layers in the photo editor's document (features.drawLayers, OFF): strokes the server accepts, the eraser that removes whole
// strokes, and the layer's shape, checked against the server's own limits (backend/app/layers.py).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import * as D from '../src/lib/layerDoc.ts';

const pen = (pts: [number, number][]) => D.makeStroke('pen', "#FF0000", 0.05, 1, pts)!;

test('a stroke is only what the server accepts: a known tool, #RRGGBB, points in the box, a shape exactly two points', () => {
  assert.ok(D.makeStroke('pen', '#FF0000', 0.05, 1, [[0, 0.5], [1, 0.5]]));
  assert.equal(D.makeStroke('spray', '#FF0000', 0.05, 1, [[0, 0], [1, 1]]), null);
  assert.equal(D.makeStroke('pen', 'red', 0.05, 1, [[0, 0], [1, 1]]), null);
  assert.equal(D.makeStroke('pen', '#FF0000', 0.05, 1, [[0, 0]]), null);                          // one point is no stroke
  assert.equal(D.makeStroke('rect', '#FF0000', 0.05, 1, [[0, 0], [0.5, 0.5], [1, 1]]), null);    // a shape is two points
  const s = D.makeStroke('pen', '#FF0000', 0.5, 0, [[-0.2, 1.4], [0.123456, 0.5]])!;
  assert.deepEqual(s.points, [[0, 1], [0.1235, 0.5]]);                                             // clamped to the box, rounded to 4 places
  assert.equal(s.width, 0.2); assert.equal(s.opacity, 0.05);                                       // the ranges the server keeps
});

test('the eraser removes whole strokes it touches, and leaves the rest as they were', () => {
  const a = D.makeStroke('pen', '#FF0000', 0.05, 1, [[0, 0.2], [1, 0.2]])!;     // a line near the top
  const b = D.makeStroke('pen', '#00FF00', 0.05, 1, [[0, 0.8], [1, 0.8]])!;     // a line near the bottom
  const left = D.eraseStrokes([a, b], [0.5, 0.2], 0.02);
  assert.deepEqual(left, [b]);                                                   // a is gone as a whole, b is kept
  assert.deepEqual(D.eraseStrokes([a, b], [0.5, 0.5], 0.02), [a, b]);           // touching nothing removes nothing
});

test('the eraser reaches a shape by its outline, not its inside', () => {
  const r = D.makeStroke('rect', '#0000FF', 0.02, 1, [[0.2, 0.2], [0.8, 0.8]])!;
  assert.deepEqual(D.eraseStrokes([r], [0.5, 0.5], 0.02), [r]);                 // the middle is empty: still there
  assert.deepEqual(D.eraseStrokes([r], [0.2, 0.5], 0.02), []);                  // on the left edge: gone
});

test('the eraser counts distance in box widths, so a tall box is not stretched', () => {
  const v = D.makeStroke('pen', '#FF0000', 0.05, 1, [[0.5, 0], [0.5, 1]])!;    // a vertical line, down the whole box
  const layer = { kind: 'draw', value: 'draw', aspect: 2, strokes: [v] } as any;   // a box twice as tall as wide
  assert.equal(D.eraseFromLayer(layer, [0.6, 0.5], 0.15), null);                 // 0.1 across: erased
  assert.ok(D.eraseFromLayer(layer, [0.7, 0.5], 0.15));                          // 0.2 across: kept
  assert.ok(D.eraseFromLayer(layer, [0.5, 1.1], 0.15));                          // 0.1 down is 0.2 box widths at this aspect: kept
});

test('a drawing layer carries its strokes in the box and its aspect, and is full at the server\'s limit', () => {
  const l = D.drawLayer([], 1.5, { size: 0.5 });
  assert.equal(l.kind, 'draw'); assert.equal(l.aspect, 1.5); assert.equal(l.size, 0.5); assert.deepEqual(l.strokes, []);
  assert.equal(D.drawLayer([], 99).aspect, 5);                                                        // the server's range
  let full = D.drawLayer([], 1) as any;
  for (let i = 0; i < 200; i++) full = D.addStroke(full, pen([[0, 0.5], [1, 0.5]]));
  assert.equal(full.strokes.length, 200); assert.equal(D.addStroke(full, pen([[0, 0], [1, 1]])), full);   // a 201st stroke is refused
  const heavy = D.drawLayer([], 1) as any;
  const many = Array.from({ length: 10 }, () => D.makeStroke('pen', '#FF0000', 0.05, 1, Array.from({ length: 400 }, (_, i) => [i / 400, 0.5]) as [number, number][])!);
  let h2 = heavy; for (const s of many.slice(0, 10)) h2 = D.addStroke(h2, s);
  assert.equal(h2.strokes.length, 10);                                                                // 4000 points: exactly the budget
  assert.equal(D.addStroke(h2, pen([[0, 0], [1, 1]])), h2);                                           // one more point over is refused
});

test('the eraser on a layer with nothing left says so: the layer goes', () => {
  const v = D.makeStroke('pen', '#FF0000', 0.05, 1, [[0.5, 0], [0.5, 1]])!;
  assert.equal(D.eraseFromLayer(D.drawLayer([v], 1) as any, [0.5, 0.5], 0.05), null);
});

test('an R90 drawing becomes one draw layer per photo, with the same mapping as the server (layer_draw.from_r90)', () => {
  const R90 = [{ color: '#FF0000', width: 36, photo: 0, points: [0.1, 0.5, 0.9, 0.5] },
               { color: '#00FF00', width: 4, photo: 1, points: [0.1, 0.1, 0.2, 0.2] },
               { color: 'bad', width: 4, photo: 0, points: [0, 0, 1, 1] }];
  const L = D.fromR90(R90, 0, 1.5) as any;
  assert.equal(L.kind, 'draw'); assert.equal(L.photo, 0); assert.equal(L.aspect, 1.5); assert.equal(L.size, 1);
  assert.deepEqual(L.strokes, [{ tool: 'pen', color: '#FF0000', width: 0.1, opacity: 1, points: [[0.1, 0.5], [0.9, 0.5]] }]);
  assert.equal((D.fromR90(R90, 1, 1) as any).strokes[0].color, '#00FF00');
  assert.equal(D.fromR90(R90, 5, 1), null); assert.equal(D.fromR90('nope', 0, 1), null);
  const big = D.fromR90([{ color: '#FF0000', width: 40, photo: 0, points: Array.from({ length: 1000 }, (_, i) => (i % 2 ? 1 : 0)) }], 0, 1) as any;
  assert.equal(big.strokes[0].points.length, 400);                                         // 500 points: thinned to the stroke limit, first and last kept
  assert.deepEqual(big.strokes[0].points[0], [0, 1]);
});
