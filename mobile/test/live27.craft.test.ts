import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { doorOf, nightList, noDoor, pieceOf, racers, roomThings, shorter, wallOf, wallPath, WALL } from '../src/lib/live27/craftReal';
const way = (by: string, km: number, m: number, low?: number) => ({ by, km, minutes: [m, m] as [number, number], fare: low === undefined ? null : { low, high: low + 50 } });
test('the ways race by their own numbers; a cheapest needs two known fares; one way is no race', () => {
  const r = racers([way('car', 140, 160), way('train', 138, 200, 90), way('bus', 150, 220, 120)]); assert.deepEqual(r.map(x => [x.tag, x.way.by]), [['fast', 'car'], ['cheap', 'train']]);   // the train is the shortest too: it stands once
  assert.equal(r[0].part, 1); assert.equal(r[1].part, 0.8); assert.deepEqual(racers([way('car', 140, 160), way('bike', 130, 190, 5)]).map(x => x.tag), ['fast', 'short']); assert.deepEqual(racers([way('car', 1, 10)]), []);
});
test('a circle maps back to the piece of the whole photo that was shown', () => {
  assert.deepEqual(pieceOf('0,0,360,480', 300, 400), { sx: 0, sy: 0, sw: 1, sh: 1 }); const w = pieceOf('0,0,360,480', 600, 400)!; assert.equal(w.sx, 0.25); assert.equal(w.sw, 0.5);   // a wide photo: the middle
  const t = pieceOf('90,120,180,240', 300, 800)!; assert.ok(Math.abs(t.sy - (0.35 * 400 + 100) / 800) < 1e-9 && Math.abs(t.sh - 0.125) < 1e-9);
  for (const bad of ['1,2,3', 'a,b,c,d', '10,10,12,12', 5, null]) assert.equal(pieceOf(bad, 300, 400), null); assert.equal(pieceOf('0,0,99,99', 0, 0), null);
});
test('only things with a real kind of help stand in the room', () => {
  assert.deepEqual(roomThings([{ id: 'cleaning', name: 'Cleaning' }, { id: 'garden', name: 'Garden care' }]).map(x => [x.id, x.kind]), [['sofa', 'cleaning'], ['plant', 'garden'], ['floor', 'cleaning']]);
  assert.deepEqual(roomThings([{ id: 'x1', name: 'AC service' }]).map(x => x.id), ['ac']); assert.deepEqual(roomThings([{ id: 'cityguide', name: 'City guide' }]), []);
});
test('at the door is the helper\'s own word, never the clock', () => {
  const v = { state: 'yes', step: 'way', store: { name: 'Asha' }, times: { way: 1 }, about: 20, delay: null }, min = 60_000;
  assert.deepEqual(doorOf(v, 10 * min + 1), { name: 'Asha', state: 'way', part: 0.5, mins: 10 }); assert.deepEqual(doorOf(v, 90 * min + 1), { name: 'Asha', state: 'way', part: 0.95, mins: 0 }); assert.equal(doorOf({ ...v, delay: { minutes: 20 } }, 10 * min)!.mins, 30);
  assert.equal(doorOf({ ...v, about: null }, 5)!.part, null); assert.equal(doorOf({ ...v, step: 'here' }, 5)!.state, 'here'); assert.equal(doorOf({ ...v, step: null }, 5), null); assert.equal(doorOf({ ...v, state: 'cancelled' }, 5), null);
});
test('the wall takes one photo for each post, nothing locked, paid for or a video', () => {
  const p = (id: string, more: object = {}) => ({ id, mediaUrl: `/${id}.jpg`, mediaKind: 'image', text: ' a  b ', ...more });
  assert.deepEqual(wallOf([p('1'), p('1'), p('2', { mediaKind: 'video' }), p('3', { sponsored: true }), p('4', { earlyAccess: { locked: true } }), p('5', { kind: 'thought' }), p('6', { media: [{ url: '/x.jpg', kind: 'image' }, { url: '/y.jpg', kind: 'image' }] })], u => 'h' + u).map(x => [x.id, x.url, x.say]), [['1', 'h/1.jpg', 'a b'], ['6', 'h/x.jpg', 'a b']]);
  assert.equal(wallOf(Array.from({ length: 60 }, (_, i) => p('n' + i)), u => u).length, WALL);
});
test('small ones: the evening, the energy line, the yes that has one way out', () => {
  assert.deepEqual(nightList('1,5,9,x,2'), [1, 5, 2]); assert.deepEqual(nightList(3), []); assert.equal(shorter(Array.from({ length: 3600 }, (_, i) => (i === 1234 ? 1 : 0))).filter(x => x === 1).length, 1); assert.equal(shorter([1, 2]).length, 2);
  const src = readFileSync(new URL('../src/components/engines/live27/craft.tsx', import.meta.url), 'utf8'); assert.equal(src.split('/send`').length, 2); assert.ok(src.includes('yesBody(it)') && !src.includes('/pay'));
  const page = readFileSync(new URL('../../backend/app/assets/live/g_craft.js', import.meta.url), 'utf8'); for (const n of ['Amma', 'Arjun', 'Kabir', '₹']) assert.ok(!page.includes(n), n);   // no sample people or prices in the page
});
/** The page's own drawings without a page: only what their counting needs, everything that draws or sounds does nothing. */
function engine(id: string, data: unknown, o: Record<string, unknown>) {
  const src = readFileSync(new URL('../../backend/app/assets/live/g_craft.js', import.meta.url), 'utf8').replace("'use strict';", ''), acts: [string, unknown][] = [], LV: any = { data, quiet: true, act: (n: string, v: unknown) => acts.push([n, v]) };
  const any: any = new Proxy(function () {}, { get: (_t, k) => (k === Symbol.toPrimitive ? () => 0 : any), apply: () => any, set: () => true });
  const make: Record<string, (o: any) => any> = {}, has: Record<string, unknown> = { LV, W: 360, H: 480, PI: Math.PI, TAU: Math.PI * 2, abs: Math.abs, max: Math.max, min: Math.min, floor: Math.floor, round: Math.round, sin: Math.sin, cos: Math.cos, exp: Math.exp, NOW: 1,
    clamp: (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix: (a: number, b: number, k: number) => a + (b - a) * k, near: (a: number, b: number, k: number, dt: number) => a + (b - a) * (1 - Math.exp(-k * dt)), mod: (a: number, b: number) => ((a % b) + b) % b, LL: (n: number) => Array.from({ length: n }, (_, i) => i),
    chipTap: (p: any, k: string) => (p.tap && p.tap[0] === k ? +p.tap.slice(1) : -1), TR: (s: string) => s, Sparks: class { a: unknown[] = []; add() {} step() {} draw() {} }, REAL: [], REALLY: {}, E: (i: string, ...a: any[]) => { make[i] = a[a.length - 1]; }, Math, Number, Array, Object, String, Infinity, isFinite, Set, Map, Uint8Array, undefined };
  new Function('S', `with(S){${src}}`)(new Proxy(has, { has: () => true, get: (t, k) => (k === Symbol.unscopables ? undefined : k in t ? t[k as string] : any) }));
  const at = make[id](o); return { at, acts, LV, step: (p: object = {}, dt = 0.05) => at.step(dt, { d: 0, j: 0, u: 0, real: 1, tap: '', from: '', x: 0, y: 0, dx: 0, dy: 0, ...p }) };
}
test('a failed yes can be held again, but only after the finger was lifted', () => {
  const D = { id: 'a', mark: 'f', title: 't', words: 'w', where: 'x', cost: '₹0', ends: '', state: '' }, e = engine('yes', D, { h: 1 }), hold = (n: number) => { for (let i = 0; i < n; i++) e.step({ d: 1, from: 'y' }); };
  hold(25); assert.deepEqual(e.acts, [['yes', 'a|f']]); hold(25); assert.equal(e.acts.length, 1);
  e.LV.data = { ...D, state: 'busy' }; hold(25); e.LV.data = { ...D, state: 'failed' }; hold(60); assert.equal(e.acts.length, 1);   // the finger never left
  e.step(); hold(25); assert.equal(e.acts.length, 2); e.LV.data = { ...D, state: 'done' }; e.step(); hold(60); assert.equal(e.acts.length, 2);
});
test('the score of the sounds is the person\'s own, and too early is not late', () => {
  const e = engine('foley', null, { sp: 1, help: false }), tap = (k: number, real = 1) => e.step({ d: 1, j: 1, from: 'p' + k, real }, 0); const to = (t: number) => { while (now < t - 1e-6) { e.step({ real: 0 }, 0.05); now += 0.05; } }; let now = 0;
  to(1); tap(0, 0); assert.equal(e.at.say(), 'Silent clip');   // the picture plays by itself: no score
  to(1.35); tap(0); assert.equal(e.at.say(), '60% in time'); assert.ok(e.at.busy());
  const page = readFileSync(new URL('../../backend/app/assets/live/g_craft.js', import.meta.url), 'utf8'); assert.ok(page.includes("ahead?'Early':'Late'"));
});
test('a light picked in the picture can be changed back with the mark that was set before', () => {
  const o = { m: 'Film night', d: 1 }, e = engine('mood', null, o); e.step({ tap: 'm1' }); assert.equal(e.at.say(), 'Party'); assert.equal(o.m, 'Party'); o.m = 'Film night'; e.step(); assert.equal(e.at.say(), 'Film night');
});
test('while something is finishing the picture says so, then it may stand still', () => {
  const D = { name: 'x', state: 'way', part: 0.5, mins: 5, photo: '' }, e = engine('knock', D, { kn: false }), go = (s: number) => { for (let i = 0; i < s * 20; i++) e.step(); }; assert.ok(e.at.busy()); go(4); assert.ok(!e.at.busy()); e.LV.data = { ...D, state: 'here' }; assert.ok(e.at.busy()); go(6); assert.ok(!e.at.busy());
  const c = engine('cue', { sent: { heart: 0, fire: 0, laugh: 0, clap: 0, wow: 0 }, shut: false }, { b: 100 }); c.step(); assert.ok(!c.at.busy()); c.LV.data = { sent: { heart: 3, fire: 0, laugh: 0, clap: 0, wow: 0 }, shut: false }; c.step(); assert.ok(c.at.busy());
});
test('a boosted post never hangs on the wall without its mark, and the wall asks for a plain page', () => {
  assert.deepEqual(wallOf([{ id: '7', mediaUrl: '/7.jpg', mediaKind: 'image', boosted: true }, { id: '8', mediaUrl: '/8.jpg', mediaKind: 'image' }], u => u).map(x => x.id), ['8']);
  assert.equal(wallPath(null), '/feed/v2?mode=foryou&kind=photo&plain=true'); assert.ok(wallPath('a&b').endsWith('&cursor=a%26b'));
});
test('a delay told before setting out is not counted twice; each visit gets its own words', () => {
  const v = { state: 'yes', step: 'way', store: { name: 'Asha' }, times: { way: 1 }, about: 20 }, now = 10 * 60_000 + 1; assert.equal(doorOf({ ...v, delay: { minutes: 20, at: 0 } }, now)!.mins, 10); assert.equal(doorOf({ ...v, delay: { minutes: 20, at: 5 } }, now)!.mins, 30);
  assert.deepEqual([['yes', null], ['yes', 'started'], ['came', 'ended'], ['asked', null], ['search', null], ['cancelled', 'way'], ['missed', null]].map(([state, step]) => noDoor({ state: state!, step })), ['wait', 'working', 'finished', 'asked', 'asked', 'off', 'off']);
});
