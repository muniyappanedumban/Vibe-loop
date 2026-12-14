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

test('a whole new list from an editor is one undo step; the same list is none (Studio lift)', () => {
  let h = D.lNew([T('a')]); const same = h.now;
  assert.equal(D.lSet(h, same), h);
  h = D.lSet(h, [T('a'), T('b')]); h = D.lSet(h, [T('b')]);
  assert.deepEqual(D.lUndo(h).now.map(l => l.value), ['a', 'b']); assert.deepEqual(D.lUndo(D.lUndo(h)).now.map(l => l.value), ['a']);
});

test('Studio keeps its layers in the layerDoc history, with the same setLayers shape as before', async () => {
  const { readFileSync } = await import('node:fs'); const s = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8');
  assert.match(s, /const \[lh, setLh\] = useState<LHist>\(\(\) => lNew\(\[\]\)\); const layers = lh\.now/);
  assert.match(s, /setLh\(h => lSet\(h, \(typeof v === 'function' \? v\(h\.now/);
  assert.doesNotMatch(s, /useState<Layer\[\]>\(\[\]\)/);
});

test('a change with the same layers is no undo step (by value, not reference)', () => {
  let h = D.lNew([T('a'), T('b')]); h = D.lSet(h, [T('a'), T('b')]);      // new arrays, same content
  assert.equal(h.past.length, 0);
  h = D.lSet(h, h.now.map(l => ({ ...l }))); assert.equal(h.past.length, 0);
  h = D.lSet(h, [T('a'), { ...T('b'), color: '#FF0000' }]); assert.equal(h.past.length, 1);
});

test('a drag is one undo step however many frames it has; a drag that changes nothing is none', () => {
  let h = D.lNew([T('a')]);
  h = D.lBegin(h); for (let i = 1; i <= 30; i++) h = D.lLive(h, [{ ...T('a'), x: 0.5 + i / 100 }]); h = D.lEnd(h);
  assert.equal(h.past.length, 1); assert.equal(h.now[0].x, 0.8); assert.equal(h.live, undefined);
  h = D.lUndo(h); assert.equal(h.now[0].x, 0.5); h = D.lRedo(h); assert.equal(h.now[0].x, 0.8);
  let g = D.lNew([T('a')]); g = D.lEnd(D.lLive(D.lBegin(g), [T('a')])); assert.equal(g.past.length, 0);   // back where it started
  let k = D.lBegin(D.lBegin(D.lNew([T('a')]))); assert.equal(k.past.length, 0);                              // begin alone records nothing
});

test('a no-op touch after Undo keeps Redo; at the cap it keeps the oldest step', () => {
  let h = D.lSet(D.lSet(D.lNew([T('a')]), [T('b')]), [T('c')]); h = D.lUndo(h);
  const before = JSON.stringify([h.past, h.now, h.future]);
  h = D.lEnd(D.lLive(D.lBegin(h), [T('b')]));
  assert.equal(JSON.stringify([h.past, h.now, h.future]), before); assert.equal(D.lRedo(h).now[0].value, 'c');
  let k = D.lNew([T('0')]); for (let i = 1; i <= D.LHISTORY + 5; i++) k = D.lSet(k, [T(String(i))]);
  const oldest = k.past[0][0].value; k = D.lEnd(D.lBegin(k));
  assert.equal(k.past.length, D.LHISTORY); assert.equal(k.past[0][0].value, oldest);
});

test('a real drag after Undo clears Redo; Undo during a drag closes it first', () => {
  let h = D.lUndo(D.lSet(D.lNew([T('a')]), [T('b')]));
  h = D.lEnd(D.lLive(D.lBegin(h), [{ ...T('a'), x: 0.9 }])); assert.equal(h.future.length, 0); assert.equal(h.past.length, 1);
  let g = D.lLive(D.lBegin(D.lNew([T('a')])), [{ ...T('a'), x: 0.9 }]); g = D.lUndo(g);
  assert.equal(g.now[0].x, T('a').x); assert.ok(!g.live); assert.equal(D.lRedo(g).now[0].x, 0.9);
});

test('dragging a layer snaps, shows guides, saves an anchor or a custom centre, and is one undo step', () => {
  let h = D.lNew([T('a')]); const W = 1000, H = 1000;
  let r = D.dragLayer(h, 0, { x: 503, y: 300 }, W, H); assert.equal(r.guides.x, 500); assert.equal(r.guides.y, null);
  assert.equal(r.h.now[0].x, 0.5); assert.equal(r.h.now[0].y, 0.3);
  r = D.dragLayer(r.h, 0, { x: 498, y: 502 }, W, H); assert.equal(r.guides.anchor, 'mc'); assert.equal(r.h.now[0].anchor, 'mc');
  h = D.lEnd(r.h); assert.equal(h.past.length, 1); assert.equal(D.lUndo(h).now[0].value, 'a');
});

test('every layer has a stable id: made once, kept through edits, undo/redo and reorder; new on duplicate; never sent', async () => {
  let h = D.lNew([T('a'), T('b')]); const [a, b] = h.now.map(l => l.id as string); assert.ok(a && b && a !== b);
  h = D.updateLayer(h, 0, { color: '#FF0000' }); assert.equal(h.now[0].id, a);
  h = D.lSet(h, h.now.map(l => ({ ...l, x: 0.2 }))); assert.deepEqual(h.now.map(l => l.id), [a, b]);
  h = D.toFront(h, 0); assert.deepEqual(h.now.map(l => l.id), [b, a]);
  h = D.lRedo(D.lUndo(h)); assert.deepEqual(h.now.map(l => l.id), [b, a]);
  h = D.duplicateLayer(h, 0); assert.equal(h.now.length, 3); assert.ok(h.now[1].id !== b && h.now[0].id === b);
  h = D.lSet(h, [...h.now, T('new')]); assert.ok(h.now[3].id && !h.now.slice(0, 3).some(l => l.id === h.now[3].id));
  const { layerBody } = await import('../src/lib/layers'); assert.equal((layerBody(h.now[0] as any) as any).id, undefined);
});
