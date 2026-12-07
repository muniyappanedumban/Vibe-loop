// R187 the photo editor's layer document: undo/redo, order, bounds, snap, export words, not-available.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import * as D from '../src/lib/layerDoc.ts';
import { place } from '../src/lib/placement.ts';

const T = (v: string): D.EdLayer => ({ kind: 'text', value: v, x: 0.5, y: 0.5, size: 0.2 });

test('every edit is one undo step; redo comes back; a new edit after undo drops the redo', () => {
  let h = D.lNew(); h = D.addLayer(h, T('a')); h = D.addLayer(h, T('b')); h = D.updateLayer(h, 0, { x: 0.1 });
  assert.equal(h.now[0].x, 0.1); h = D.lUndo(h); assert.equal(h.now[0].x, 0.5); h = D.lRedo(h); assert.equal(h.now[0].x, 0.1);
  h = D.lUndo(D.lUndo(h)); assert.deepEqual(h.now.map(l => l.value), ['a']); assert.ok(D.canRedo(h));
  h = D.removeLayer(h, 0); assert.equal(h.now.length, 0); assert.ok(!D.canRedo(h));
  let big = D.lNew(); for (let i = 0; i < 80; i++) big = D.addLayer(big, T(String(i))); assert.equal(big.past.length, D.LHISTORY);
  assert.equal(D.updateLayer(h, 5, { x: 1 }), h);                                    // no such layer: nothing changes, no step
});

test('order: forward, backward, to front, to back; the list order is the draw order', () => {
  let h = D.lNew(['a', 'b', 'c', 'd'].map(T));
  h = D.forward(h, 0); assert.deepEqual(h.now.map(l => l.value), ['b', 'a', 'c', 'd']);
  h = D.toFront(h, 1); assert.deepEqual(h.now.map(l => l.value), ['b', 'c', 'd', 'a']);
  h = D.toBack(h, 3); assert.deepEqual(h.now.map(l => l.value), ['a', 'b', 'c', 'd']);
  assert.equal(D.backward(h, 0), h);                                                // already at the back: no step
  h = D.duplicateLayer(h, 1); assert.deepEqual(h.now.map(l => l.value), ['a', 'b', 'b', 'c', 'd']);
});

test('bounds: corners of the turned box around the same centre the export uses', () => {
  const l = { ...T('x'), anchor: 'tr' as const, rot: 90 }; const b = D.bounds(l, 1080, 1920, 0.5); const p = place(l, 1080, 1920, 0.5);
  assert.deepEqual(b.centre, { x: p.cx, y: p.cy });
  assert.ok(Math.abs((b.box.right - b.box.left) - p.h) < 0.01 && Math.abs((b.box.bottom - b.box.top) - p.w) < 0.01);   // a quarter turn swaps them
  const u = D.bounds(T('y'), 100, 100); assert.deepEqual(u.box, { left: 40, top: 40, right: 60, bottom: 60 });
});

test('snap: anchors first, then the middle and safe-area lines, within reach only', () => {
  const t = D.snapTargets(1080, 1920, 216, 108);
  assert.equal(D.snap({ x: 164, y: 110 }, t).anchor, 'tl');
  const s = D.snap({ x: 543, y: 1000 }, t); assert.equal(s.x, 540); assert.equal(s.anchor, null);
  assert.deepEqual(D.snap({ x: 300, y: 300 }, t), { x: null, y: null, anchor: null });
});

test('the export answer in words, and the not-available state', () => {
  const w = D.exportWords({ url: '/media/x.jpg', skipped: [1], notApplied: ['filter'] }, [T('a'), { kind: 'emoji', value: 'x', x: 0, y: 0 }], 1080, 1350);
  assert.equal(w.size, '1080 × 1350'); assert.equal(w.notes.length, 2); assert.match(w.notes[0].text, /an emoji/);
  assert.equal(D.available({ exportLayers: true }), true); assert.equal(D.available({}), false); assert.equal(D.available(undefined), false);
});
