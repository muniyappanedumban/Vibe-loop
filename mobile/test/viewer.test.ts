import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as G from '../src/lib/viewerGestures.ts';
import { after, counter, indexOf, postItems, shown, step } from '../src/lib/viewerSet.ts';

const W = 400, H = 800, V = (o = {}) => ({ ...G.HOME, ...o });
const T = (x: number, y: number) => ({ pageX: x, pageY: y });
const its = (...k: string[]) => k.map(key => ({ key, kind: 'image' as const, uri: 'u' + key }));
const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('pinch scales between 1x and 4x and starts from where it was', () => {
  const s = { v: V({ k: 2 }), d: 100 }, l = { a: 0, r: 0 };
  assert.equal(G.pinch(s, l, [T(0, 0), T(150, 0)]).v.k, 3);
  assert.equal(G.pinch(s, l, [T(0, 0), T(900, 0)]).v.k, 4);
  assert.equal(G.pinch(s, l, [T(0, 0), T(1, 0)]).v.k, 1);
  assert.equal(G.pinch({ v: V(), d: 0 }, l, [T(0, 0), T(50, 0)]).v.k, 1);      // both fingers on one point: no divide by zero
});
test('twist goes through a full 360° and more, without jumping at 180°', () => {
  let last = { a: 0, r: 0 }, v = V(), prev = 0;
  for (let d = 10; d <= 450; d += 10) { const q = (d * Math.PI) / 180; const r = G.pinch({ v: V(), d: 100 }, last, [T(0, 0), T(100 * Math.cos(q), 100 * Math.sin(q))]); last = r.last; v = r.v; assert.ok(Math.abs(v.r - prev - 10) < 1e-6, `jump at ${d}`); prev = v.r; }
  assert.ok(Math.abs(v.r - 450) < 1e-6);
  last = { a: 0, r: 0 }; prev = 0;
  for (let d = -10; d >= -450; d -= 10) { const q = (d * Math.PI) / 180; const r = G.pinch({ v: V(), d: 100 }, last, [T(0, 0), T(100 * Math.cos(q), 100 * Math.sin(q))]); last = r.last; assert.ok(Math.abs(r.v.r - prev + 10) < 1e-6, `jump at ${d}`); prev = r.v.r; }
  for (const [a, b] of [[44, 0], [46, 90], [-46, 270], [359, 0], [450, 90], [-450, 270], [0, 0]]) assert.equal(G.snap(a), b);
});
test('lifting the fingers: quarter turn, home near 1x, pan kept inside', () => {
  assert.deepEqual(G.settle(V({ k: 1.01, x: 30, r: 100 }), W, H), V({ r: 90 }));
  assert.deepEqual(G.settle(V({ k: 2, x: 999, y: -999 }), W, H), V({ k: 2, x: 200, y: -400 }));
});
test('one finger: nothing until 12 px; then across or down', () => {
  assert.equal(G.decide(11, 11, V(), 200, W), null);
  assert.equal(G.decide(12, 0, V(), 200, W), 'h'); assert.equal(G.decide(3, -20, V(), 200, W), 'v');
});
test('zoomed in: drags pan; only a swipe in from the edge changes item', () => {
  const z = V({ k: 2 });
  assert.equal(G.decide(-60, 0, z, 200, W), 'pan'); assert.equal(G.decide(0, 60, z, 200, W), 'pan');
  assert.equal(G.decide(60, 0, z, 200, W), 'pan'); assert.equal(G.decide(60, 0, z, 29, W), 'pan');
  assert.equal(G.decide(60, 0, z, 10, W), 'h'); assert.equal(G.decide(-60, 0, z, 395, W), 'h');
  assert.equal(G.decide(-60, 0, z, 10, W), 'pan');                             // outwards from the left edge
});
test('outcomes: swipe, flick, close, feed, right-to-left', () => {
  const o = (a: any, dx: number, dy: number, vx = 0, vy = 0, feed = false, rtl = false) => G.outcome(a, dx, dy, vx, vy, W, feed, rtl);
  assert.equal(o('h', -100, 0), 'next'); assert.equal(o('h', 100, 0), 'prev'); assert.equal(o('h', -40, 0), 'stay');
  assert.equal(o('h', -40, 0, -0.9), 'next'); assert.equal(o('h', -100, 0, 0, 0, false, true), 'prev');
  assert.equal(o('h', -40, 0, 0.9), 'stay');                                   // flicked back: changed their mind
  assert.equal(o('v', 0, 120), 'close'); assert.equal(o('v', 0, -300), 'stay'); assert.equal(o('v', 0, 50), 'stay');
  assert.equal(o('v', 0, -120, 0, 0, true), 'up'); assert.equal(o('v', 0, 120, 0, 0, true), 'down');   // with a feed, down never closes
  assert.equal(o('pan', -300, 300), 'stay'); assert.equal(o(null, -300, 0), 'stay');
});
test('tap, double tap, buttons and Reset', () => {
  assert.equal(G.isTap(3, 3, 100), true); assert.equal(G.isTap(9, 0, 100), false); assert.equal(G.isTap(0, 0, 500), false);
  assert.equal(G.doubleTap(V({ r: 90 })).k, 2); assert.deepEqual(G.doubleTap(V({ k: 3, x: 9, r: 90 })), V({ r: 90 }));
  let v = V(); for (let n = 0; n < 9; n++) v = G.zoomBy(v, 1.5, W, H); assert.equal(v.k, 4);
  for (let n = 0; n < 9; n++) v = G.zoomBy(v, 1 / 1.5, W, H); assert.equal(v.k, 1);
  v = V(); for (const d of [90, 180, 270, 0]) { v = G.quarter(v); assert.equal(v.r, d); }
  assert.equal(G.atHome(V()), true); assert.equal(G.atHome(V({ r: 90 })), false); assert.equal(G.atHome(V({ k: 2 })), false);
  assert.equal(G.fit(0, W, H), 1); assert.equal(G.fit(90, W, H), 0.5); assert.equal(G.fit(270, H, W), 0.5);
});
test('position is a key: items arriving before it do not move it', () => {
  assert.equal(step(its('a', 'b', 'c'), 'b', 1), 'c'); assert.equal(step(its('x', 'y', 'a', 'b', 'c'), 'b', 1), 'c');
  assert.equal(step(its('a'), 'a', 1), null); assert.equal(step(its('a', 'c'), 'b', 1), null);
  assert.equal(indexOf(its('x', 'b'), 'b'), 1);
});
test('a removed item is never replaced by its neighbour on its own; moving on goes to the nearest one left', () => {
  const was = its('a', 'b', 'c', 'd');
  assert.equal(shown(undefined, 0), 'missing');
  assert.equal(after(was, its('a', 'c', 'd'), 'b'), 'c'); assert.equal(after(was, its('a'), 'b'), 'a');
  assert.equal(after(was, its('z'), 'b'), null); assert.equal(after(was, [], 'b'), null);
});
test('counter never invents a total', () => {
  const l = its('a', 'b', 'c');
  assert.equal(counter(l, 'b'), '2 of 3'); assert.equal(counter(l, 'b', null, true), '2 of 3+'); assert.equal(counter(l, 'b', 41, true), '2 of 41');
  assert.equal(counter(its('a'), 'a'), ''); assert.equal(counter(its('a'), 'a', null, true), '1 of 1+'); assert.equal(counter(l, 'gone'), '');
});
test('what is shown', () => {
  const i = its('a')[0];
  assert.equal(shown(i, 5), 'media'); assert.equal(shown({ ...i, expiresAt: 5 }, 5), 'expired'); assert.equal(shown({ ...i, expiresAt: 6 }, 5), 'media');
  for (const s of ['gone', 'held'] as const) assert.equal(shown({ ...i, state: s }, 5), 'missing');
  assert.equal(shown({ ...i, state: 'pending' }, 5), 'pending'); assert.equal(shown({ ...i, state: 'failed' }, 5), 'failed');
});
test("a post's media: order, kinds, and edits exactly as the card uses them", () => {
  const abs = (u: string) => 'H' + u;
  const many = postItems({ id: 'p', text: 'hi', edit: { trimStart: 1 }, canvas: { photos: [null, { rotate: 90 }] }, media: [{ url: '/a', kind: 'video' }, { url: '/b', kind: 'image' }] }, abs);
  assert.deepEqual(many.map(m => [m.key, m.kind, m.uri, m.edit, m.photoEdit]), [['p:0', 'video', 'H/a', { trimStart: 1 }, undefined], ['p:1', 'image', 'H/b', null, { rotate: 90 }]]);
  assert.deepEqual(postItems({ id: 'p', mediaUrl: '/v', mediaKind: 'video', text: '' }, abs).map(m => [m.key, m.kind, m.caption]), [['p:0', 'video', undefined]]);
  assert.deepEqual(postItems({ id: 'p', text: 'words only' }, abs), []);
});
test('OFF means today: the switch must be exactly true, and the old viewer is still what opens', () => {
  assert.match(read('../src/components/MediaViewer.tsx'), /features as any\)\.mediaViewer === true/);
  const card = read('../src/screens/Social.tsx');
  assert.match(card, /const nvOn = useViewerOn\(\)/); assert.match(card, /nvOn \? nv\.open\(/); assert.match(card, /: mv\.open\(\{ uri: mediaUri\(u\)!/);
  assert.match(read('../../backend/app/config_resolver.py'), /BASE\["features"\]\["mediaViewer"\] = False/);
});
test('the viewer never fetches, saves, shares or logs an address, and Zaps do not use it', () => {
  const s = read('../src/components/MediaViewer.tsx');
  for (const bad of [/\bcall\(/, /fetch\(/, /Share\./, /console\./, /Clipboard/, /Linking/]) assert.doesNotMatch(s, bad);
  const z = read('../src/chat/screens/Parity.tsx'); assert.doesNotMatch(z.slice(z.indexOf('export function SnapView')), /useViewer|components\/MediaViewer/);
});
