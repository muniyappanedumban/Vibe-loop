import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as G from '../src/lib/viewerGestures.ts';
import { VIEWER_LAYOUT as LY, after, closeOnReturn, counter, gridSet, indexOf, postItems, postOf, shown, step, wants, fitted } from '../src/lib/viewerSet.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const W = 400, H = 800, V = (o = {}) => ({ ...G.HOME, ...o });
const T = (x: number, y: number) => ({ pageX: x, pageY: y });
const its = (...k: string[]) => k.map(key => ({ key, kind: 'image' as const, uri: 'u' + key }));
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');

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
  assert.equal(after(was, its('a', 'c', 'd'), 'b', -1), 'a'); assert.equal(after(was, its('c', 'd'), 'b', -1), 'c'); assert.equal(after(was, its('z'), 'b'), 'z'); assert.equal(after([], its('z'), 'b', -1), 'z'); assert.equal(after(was, [], 'b'), null);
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
test('on its side, a zoomed picture is bounded by what is really drawn', () => {
  // 400×800 screen, quarter turn: drawn 400 wide × 200 high at 1x
  assert.deepEqual(G.clampPan(V({ k: 2, r: 90, x: 999, y: 999 }), W, H), V({ k: 2, r: 90, x: 200, y: 0 }));     // 800×400: sideways only
  assert.deepEqual(G.clampPan(V({ k: 4, r: 270, x: -999, y: -999 }), W, H), V({ k: 4, r: 270, x: -600, y: 0 })); // 1600×800: exactly as high as the screen
  assert.deepEqual(G.clampPan(V({ k: 2, r: 90, x: 999, y: 999 }), H, W), V({ k: 2, r: 90, x: 0, y: 200 }));      // landscape screen: 400×800
  assert.deepEqual(G.clampPan(V({ k: 2, r: 180, x: 999, y: 999 }), W, H), V({ k: 2, r: 180, x: 200, y: 400 }));
});
test('older and newer pages: asked for at either end, also when the viewer opens there', () => {
  const l = its('a', 'b', 'c', 'd', 'e');
  assert.deepEqual(wants(l, 'a', true, true), { prev: true, next: false }); assert.deepEqual(wants(l, 'e', true, true), { prev: false, next: true });
  assert.deepEqual(wants(l, 'c', true, true), { prev: false, next: false }); assert.deepEqual(wants(its('a'), 'a', true, true), { prev: true, next: true });
  assert.deepEqual(wants(l, 'a'), { prev: false, next: false }); assert.deepEqual(wants(l, 'gone', true, true), { prev: false, next: false });
});
test('an item that expired after the viewer opened is never drawn', () => {
  const it = { ...its('b')[0], expiresAt: 1500 };
  assert.equal(shown(it, 1000), 'media'); assert.equal(shown(it, 2000), 'expired');
  const s = read('../src/components/MediaViewer.tsx');
  assert.match(s, /shown\(it, Date\.now\(\)\)/); assert.doesNotMatch(s, /useState\(Date\.now\(\)\)/);
});
test('auto-download off waits for a tap', () => assert.equal(shown({ ...its('a')[0], state: 'tap' }, 0), 'tap'));
test('buttons are not rebuilt on each render, and back belongs to one viewer', () => {
  const s = read('../src/components/MediaViewer.tsx');
  assert.match(s, /^function B\(/m); assert.doesNotMatch(s.slice(s.indexOf('function Shell')), /const B = /);
  assert.doesNotMatch(s, /^(const|let) back\b/m); assert.match(s, /const back = useRef/);
});
test('a profile grid is one set in grid order; a Drop with nothing to view opens as a Drop', () => {
  const abs = (u: string) => u, P = [{ id: 'a', mediaUrl: '/1' }, { id: 't', kind: 'thought', text: 'x' }, { id: 'b', media: [{ url: '/2', kind: 'image' }, { url: '/3', kind: 'video' }] }, { id: 's', kind: 'audio', mediaUrl: '/4' }, { id: 'd', mediaUrl: '/5', edit: { duetOf: 'q' } }];
  const g = gridSet(P, 'b', abs)!; assert.equal(g.currentKey, 'b:0'); assert.deepEqual(g.items.map(i => i.key), ['a:0', 'b:0', 'b:1']);
  for (const id of ['t', 's', 'd', 'nope']) assert.equal(gridSet(P, id, abs), null);
  assert.equal(postOf('p:with:colons:12'), 'p:with:colons');
});
test('profile grids: off opens the Drop as today, on opens the viewer, and the Drop is one button away', () => {
  for (const f of ['Hub', 'Money']) {
    const s = read(`../src/screens/${f}.tsx`);
    assert.match(s, /const nvOn = useViewerOn\(\)/); assert.match(s, /const set = nvOn \|\| videoPost\(p\) \? gridSet\(/);      // owner 29 Dec: a video opens the viewer at once, a photo follows the switch
    assert.match(s, /if \(!set\) return navigation\.navigate\('PostDetail', \{ id: p\.id \}\)/); assert.match(s, /actions: it => \{ nv\.close\(\); navigation\.navigate\('PostDetail', \{ id: postOf\(it\.key\) \}\)/);
  }
});
test('back from the background: only an item that was on screen and has expired closes the viewer', () => {
  const it = { ...its('a')[0], expiresAt: 100 };
  assert.equal(closeOnReturn(it, 'a', 100), true); assert.equal(closeOnReturn(it, 'a', 99), false);
  assert.equal(closeOnReturn(it, 'b', 200), false);                  // it was already expired when swiped to: the sentence stays
  assert.equal(closeOnReturn(its('a')[0], 'a', 9e15), false); assert.equal(closeOnReturn(undefined, 'a', 200), false);
});
test('bar, captions and buttons share one set of sizes', () => {
  const s = read('../src/components/MediaViewer.tsx'); assert.doesNotMatch(s, /bottom \+ \d|top \+ 60/);
  assert.ok(LY.bar >= LY.buttons + 44 && LY.barHeight >= 44);
});
test('the viewer asks for the shared seek bar', () => assert.match(__RFS(new URL('../src/components/MediaViewer.tsx', import.meta.url), 'utf8'), /sound seek seekBottom=\{/));
test('what the card draws over the media is in the set: lens, place, text stickers, caption', () => {
  const abs = (u: string) => u, st = [{ kind: 'text', value: 'hi', x: 0.5, y: 0.1 }], cap = { text: 'c', color: '#fff', y: 0.2 };
  const one = (o: any) => postItems({ id: 'p', mediaUrl: '/1.jpg', ...o }, abs)[0];
  let i = one({ lens: 'warm', place: 'RS Puram, Coimbatore', canvas: { stickers: st, caption: cap } }); assert.equal(i.lens, 'warm'); assert.equal(i.city, 'Coimbatore'); assert.deepEqual(i.stickers, st); assert.deepEqual(i.over, cap);
  i = one({ lens: 'warm', canvas: { photos: [{ rotate: 90 }], stickers: st } }); assert.equal(i.lens, null); assert.deepEqual(i.stickers, st);   // Darkroom: its own filter
  i = one({ mediaKind: 'video', lens: 'warm', place: 'A, B', canvas: { stickers: st } }); assert.equal(i.lens, 'warm'); assert.equal(i.city, 'A, B'); assert.equal(i.stickers, null);
  const set = postItems({ id: 'p', lens: 'warm', canvas: { stickers: st, photos: [null, { flip: true }] }, media: [{ url: '/1', kind: 'image' }, { url: '/2', kind: 'image' }] }, abs); assert.deepEqual(set.map(x => [x.lens, x.stickers]), [['warm', null], [null, null]]);
  i = one({}); assert.deepEqual([i.lens, i.city, i.stickers, i.over], [null, null, null, null]);
});
test('a lens covers the photo only: its place inside the screen', () => {
  assert.deepEqual(fitted(1, 400, 800), { left: 0, top: 200, width: 400, height: 400 }); assert.deepEqual(fitted(0.25, 400, 800), { left: 100, top: 0, width: 200, height: 800 });
  for (const a of [null, 0, NaN, Infinity, -1]) assert.equal(fitted(a, 400, 800), null); assert.equal(fitted(1, 0, 800), null);
  const s = read('../src/components/MediaViewer.tsx'); assert.match(s, /if \(need && !box\) return null;/); assert.match(s, /overflow: 'hidden' \}, box\]\}>\{own \? pic : null\}<LensOverlay lens=\{lens\} city=\{it\.city\} live=\{false\} \/><CanvasText stickers=\{it\.stickers\} \/>/); assert.match(s, /const lens = lensWith\(it\.lens, it\.recipe, looks\);/); assert.match(s, /return <>\{own \? null : pic\}/);   // one photo, never two
  assert.match(s, /<VideoClip [^>]*lens=\{lensWith\(it\.lens, it\.recipe, looks\)\} city=\{it\.city\}/); assert.match(s, /width=\{W\}><CanvasText stickers=\{it\.stickers\} \/><\/EditedMedia>/); assert.match(s, /it\.over \? <View pointerEvents="none"/);
});

test('a caption with a missing place or colour is drawn in the middle, in white', () => {
  const over = (c: any) => postItems({ id: 'p', mediaUrl: '/1', canvas: { caption: c } }, u => u)[0].over;
  for (const y of [undefined, null, NaN, 'x']) assert.deepEqual(over({ text: 'a', y }), { text: 'a', color: '#FFFFFF', y: 0.5 }); assert.equal(over({ text: 5 }), null); assert.equal(over({ text: '' }), null); assert.equal(over({ text: 'a', y: 0 })!.y, 0);
});
test('a refreshed link only changes the source; a shape is used for its own address only, and is not waited for for ever', () => {
  const s = read('../src/components/MediaViewer.tsx'); assert.match(s, /<Photo key=\{again\} it/); assert.match(s, /fitted\(size\?\.uri === it\.uri \? size\.ar : null, W, H\)/); assert.match(s, /setTimeout\(bad, SIZE_MS\)/); assert.match(s, /if \(!need\) return; let on = true;/);
});

test('the viewer draws a lens at the strength the card does, and never a Darkroom photo’s', () => {
  const R = { look: 'warm', strength: 0.4 }, one = (o: any) => postItems({ id: 'p', mediaUrl: '/1', lens: 'warm', edit: { recipe: R }, ...o }, u => u)[0];
  assert.deepEqual(one({}).recipe, R); assert.equal(one({ canvas: { photos: [{ flip: true }] } }).recipe, null); assert.equal(one({ edit: null }).recipe, null);
  assert.equal((read('../src/components/MediaViewer.tsx').match(/lensWith\(it\.lens, it\.recipe, looks\)/g) ?? []).length, 2);
});
