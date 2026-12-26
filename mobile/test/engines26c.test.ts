// Batch 3 of the new engines (owner yes 26 Dec 2026): the rules that run on the phone. Screens and switches are checked in engines26d.test.ts.
import test from 'node:test';
import assert from 'node:assert/strict';
import { evenly, hullOf, lengthOf, tidy, type ShapeKind } from '../src/engines/shapes.ts';
import { seeded } from '../src/engines/core.ts';

// ---------------------------------------------------------------- clean shapes
type Pt = [number, number];
/** A shaky hand: every point is off by a little, and the finger does not come back to exactly where it began. */
const shaky = (p: Pt[], by: number, rnd: () => number): Pt[] => { let ax = 0, ay = 0; return p.map(([x, y]) => { ax = ax * 0.8 + (rnd() - 0.5) * by; ay = ay * 0.8 + (rnd() - 0.5) * by; return [x + ax, y + ay] as Pt; }); };
const poly = (v: Pt[], each = 22): Pt[] => v.slice(1).flatMap((b, i) => Array.from({ length: each }, (_, k) => [v[i][0] + (b[0] - v[i][0]) * k / each, v[i][1] + (b[1] - v[i][1]) * k / each] as Pt));
const ring = (cx: number, cy: number, a: number, b: number, from: number, part = 0.97): Pt[] => Array.from({ length: 60 }, (_, i) => { const t = from + i / 59 * 2 * Math.PI * part; return [cx + a * Math.cos(t), cy + b * Math.sin(t)] as Pt; });
/** What is right on the screen is `ratio` times shorter in the numbers of a tall box. */
const inBox = (p: Pt[], ratio: number): Pt[] => p.map(([x, y]) => [x, y / ratio] as Pt);

test('clean shapes: what a shaky finger draws a hundred times becomes the shape that was meant', () => {
  const rnd = seeded(26); const got: Record<string, number> = {}; const say = (want: ShapeKind, p: Pt[], ratio: number) => { const k = tidy(inBox(p, ratio), ratio, 'middle').kind; if (k === want) got[want] = (got[want] ?? 0) + 1; };
  for (let i = 0; i < 100; i++) {
    const s = 0.12 + rnd() * 0.2, cx = 0.4 + rnd() * 0.2, cy = 0.5 + rnd() * 0.2, t = rnd() * 6.28, by = s * 0.05, ratio = i % 2 ? 4 / 3 : 1;
    say('line', shaky(poly([[cx, cy], [cx + s * 1.5 * Math.cos(t), cy + s * 1.5 * Math.sin(t)]], 40), by, rnd), ratio);
    say('circle', shaky(ring(cx, cy, s, s * (0.75 + rnd() * 0.5), t), by, rnd), ratio);
    const w = s, h = s * (0.5 + rnd() * 0.6), r = (rnd() - 0.5) * 0.3, at = (x: number, y: number): Pt => [cx + x * Math.cos(r) - y * Math.sin(r), cy + x * Math.sin(r) + y * Math.cos(r)]; say('box', shaky(poly([at(-w, -h), at(w, -h), at(w, h), at(-w, h), at(-w * 0.98, -h * 0.94)]), by, rnd), ratio);
    say('triangle', shaky(poly([[cx, cy - s], [cx + s, cy + s * 0.8], [cx - s, cy + s * 0.8], [cx - s * 0.03, cy - s * 0.95]]), by, rnd), ratio);
    const L = s * 1.5, e: Pt = [cx + L * Math.cos(t), cy + L * Math.sin(t)], barb = (a: number): Pt => [e[0] - L * 0.28 * Math.cos(t + a), e[1] - L * 0.28 * Math.sin(t + a)]; say('arrow', shaky([...poly([[cx, cy], e], 40), ...poly([e, barb(0.6), e, barb(-0.6)], 10)], by * 0.7, rnd), ratio);
  }
  for (const k of ['line', 'circle', 'box', 'triangle', 'arrow']) assert.ok((got[k] ?? 0) >= 93, `${k}: ${got[k]} of 100`);
});
test('clean shapes: a circle is round on the screen also in a tall box, a box has four right corners, a level line is level', () => {
  const rnd = seeded(3), R = 4 / 3, c = tidy(inBox(shaky(ring(0.5, 0.6, 0.3, 0.29, 1), 0.012, rnd), R), R); assert.equal(c.kind, 'circle');
  const xs = c.pts.map(p => p[0]), ys = c.pts.map(p => p[1] * R), w = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys); assert.ok(Math.abs(w - h) < 0.005, `${w} ${h}`); assert.ok(Math.hypot(c.pts[0][0] - c.pts[48][0], c.pts[0][1] - c.pts[48][1]) < 1e-6, 'closed');
  const b = tidy(shaky(poly([[0.2, 0.2], [0.8, 0.22], [0.79, 0.6], [0.21, 0.59], [0.2, 0.22]]), 0.012, rnd)); assert.equal(b.kind, 'box'); assert.equal(b.pts.length, 5); for (let i = 0; i < 4; i++) { const [p, q] = [b.pts[i], b.pts[i + 1]]; assert.ok(Math.abs(p[0] - q[0]) < 1e-9 || Math.abs(p[1] - q[1]) < 1e-9); }
  const l = tidy(shaky(poly([[0.1, 0.5], [0.9, 0.53]], 50), 0.01, rnd)); assert.equal(l.kind, 'line'); assert.equal(l.pts.length, 2); assert.ok(Math.abs(l.pts[0][1] - l.pts[1][1]) < 1e-9, 'nearly level is made level');
});
test('clean shapes: letters, a tick, a wave and a scribble are not turned into something else; ends stay where they were put', () => {
  const rnd = seeded(8); const wave = Array.from({ length: 70 }, (_, i) => [0.1 + i / 69 * 0.8, 0.5 + 0.1 * Math.sin(i / 6)] as Pt), w = tidy(shaky(wave, 0.004, rnd)); assert.equal(w.kind, 'smooth');
  assert.ok(Math.hypot(w.pts[0][0] - 0.1, w.pts[0][1] - 0.5) < 0.01); assert.ok(lengthOf(w.pts) < lengthOf(shaky(wave, 0.004, rnd)) * 1.02, 'smoother, never longer');
  assert.notEqual(tidy(poly([[0.3, 0.2], [0.3, 0.7], [0.55, 0.7]])).kind, 'arrow', 'the letter L'); assert.notEqual(tidy(poly([[0.3, 0.5], [0.4, 0.6], [0.7, 0.2]])).kind, 'arrow', 'a tick');
  const scribble = Array.from({ length: 200 }, (_, i) => [0.3 + 0.3 * ((i % 20) / 20), 0.3 + i / 200 * 0.3] as Pt); assert.ok(!['circle', 'box', 'triangle'].includes(tidy([...scribble, scribble[0]]).kind));
  assert.equal(tidy([[0.5, 0.5], [0.5, 0.5]]).kind, 'same', 'a dot stays a dot'); assert.equal(tidy([[0.5, 0.5], [0.505, 0.5], [0.51, 0.5], [0.512, 0.5]]).kind, 'same');
  for (let i = 0; i < 300; i++) { const p = Array.from({ length: 2 + Math.floor(rnd() * 80) }, () => [rnd(), rnd()] as Pt), s = tidy(p, 0.5 + rnd(), (['light', 'middle', 'strong'] as const)[i % 3]); assert.ok(s.pts.length >= 2 && s.pts.every(q => q.every(v => Number.isFinite(v) && v >= 0 && v <= 1)), 'always real points inside the box'); }
});
test('clean shapes: strong changes more than light', () => {
  const rnd = seeded(5); const n = { light: 0, strong: 0 }; for (let i = 0; i < 80; i++) { const p = shaky(ring(0.5, 0.5, 0.25, 0.2, rnd() * 6, 0.86 + rnd() * 0.12), 0.035, rnd); for (const h of ['light', 'strong'] as const) if (tidy(p, 1, h).kind === 'circle') n[h]++; } assert.ok(n.strong > n.light, `${n.light} ${n.strong}`);
  assert.equal(evenly([[0, 0], [1, 0]], 5).map(p => p[0]).join(), '0,0.25,0.5,0.75,1'); assert.equal(hullOf([[0, 0], [1, 0], [1, 1], [0, 1], [0.5, 0.5]]).length, 4);
});

// ---------------------------------------------------------------- calm sounds
import { allowed, fade, LONG, MIXES, mixdown, nextLevel, render, sameMix, SOUNDS, timers } from '../src/engines/calmRules.ts';
import { RATE, wavOf } from '../src/engines/core.ts';
/** How often the line crosses zero in a second: high for crickets, low for the sea. */
const crosses = (x: Float32Array) => { let n = 0; for (let i = 1; i < x.length; i++) if ((x[i] > 0) !== (x[i - 1] > 0)) n++; return n / (x.length / RATE) / 2; };
test('calm sounds: every one is a whole loop without a click, not silent, never too loud, and always the same', async () => {
  const high: Record<string, number> = {}; let paused = 0;
  for (const k of SOUNDS) {
    const x = await render(k, async () => { paused++; }); assert.equal(x.length, Math.round(LONG[k] * RATE), k); assert.ok(x.every(Number.isFinite), k);
    const top = x.reduce((a, b) => Math.max(a, Math.abs(b)), 0), rms = Math.sqrt(x.reduce((a, b) => a + b * b, 0) / x.length); assert.ok(top <= 0.93 && rms > 0.02 && rms < 0.2, `${k} ${top} ${rms}`);
    let jump = 0; for (let i = 1; i < x.length; i++) jump = Math.max(jump, Math.abs(x[i] - x[i - 1])); assert.ok(Math.abs(x[0] - x[x.length - 1]) <= jump * 1.01, `${k}: no click where the loop starts again`);
    const part = Math.floor(x.length / 24); let quiet = 0; for (let i = 0; i < 24; i++) { let s = 0; for (let j = 0; j < part; j++) s = Math.max(s, Math.abs(x[i * part + j])); if (s < 0.0004) quiet++; } assert.equal(quiet, 0, `${k} never stops`); high[k] = crosses(x);
  }
  assert.ok(paused > 100, 'the page gets its turn while a sound is made'); assert.ok(high.rain > high.sea * 1.5 && high.sea > high.wind * 2 && high.night > high.train && high.birds > high.bells * 3, JSON.stringify(high));
  const a = await render('bells'), b = await render('bells'); assert.deepEqual([...a.slice(0, 500)], [...b.slice(0, 500)]);
});
test('calm sounds: the tanpura is in tune and every loop has its own length', async () => {
  assert.equal(new Set(Object.values(LONG)).size, SOUNDS.length); const x = await render('tanpura'), at = (f: number) => { let re = 0, im = 0; for (let i = 0; i < x.length; i++) { re += x[i] * Math.cos(2 * Math.PI * f * i / RATE); im += x[i] * Math.sin(2 * Math.PI * f * i / RATE); } return Math.hypot(re, im) / x.length; };
  assert.ok(at(261.63) > at(277.2) * 8 && at(392) > at(415.3) * 4, 'Sa and Pa, and not the notes beside them');
});
test('calm sounds: taps go up and round, the timer fades, only what the admin allows is played, a saved mix has soft ends', async () => {
  assert.deepEqual([undefined, 0, 0.3, 0.6, 1].map(nextLevel), [0.3, 0.3, 0.6, 1, 0]); assert.deepEqual(allowed(MIXES.monsoon, ['rain', 'night']), { rain: 1, night: 0.3 }); assert.deepEqual(allowed({ rain: 3, x: 1 } as any, ['rain', 'x']), { rain: 1 }); assert.ok(sameMix({ rain: 0.3 }, { rain: 0.3, sea: 0 }) && !sameMix({ rain: 0.3 }, { rain: 0.6 }));
  assert.equal(fade(null), 1); assert.equal(fade(60_000), 1); assert.ok(fade(10_000) < 0.3 && fade(0) === 0); assert.deepEqual(timers(2), [15, 30, 60, 120]); assert.deepEqual(timers(3), [15, 30, 60, 120, 180]); assert.equal(Math.max(...timers(99)), 720); for (const m of Object.values(MIXES)) assert.ok(Object.keys(m).length <= 3);
  const m = mixdown([{ one: await render('rain'), v: 1 }, { one: await render('tanpura'), v: 1 }], 12); assert.equal(m.length, 12 * RATE); assert.ok(Math.abs(m[0]) < 0.001 && Math.abs(m[m.length - 1]) < 0.001); assert.ok(m.reduce((a, b) => Math.max(a, Math.abs(b)), 0) <= 0.951); const w = wavOf(m); assert.equal(w.length, 44 + m.length * 2); assert.equal(String.fromCharCode(...w.slice(0, 4)), 'RIFF');
});

// ---------------------------------------------------------------- colours from a photo
import { bubbleKey, bubbleOf, hexOf, lookOf, LOOKS, mainColours, pair, readBubble, toLab } from '../src/engines/palette.ts';
import { checks, contrast } from '../src/lib/contrast.ts';
/** A picture of stripes: [red, green, blue, how many rows]. */
const picture = (rows: [number, number, number, number][], noise = 0, seed = 1) => { const r = seeded(seed), w = 40, d: number[] = []; let h = 0; for (const [a, b, c, n] of rows) for (let y = 0; y < n; y++, h++) for (let x = 0; x < w; x++) d.push(...[a, b, c].map(v => Math.max(0, Math.min(255, v + (r() - 0.5) * noise))), 255); return { d, w, h }; };
test('photo colours: the main colours are the ones a person would name, biggest first', () => {
  const p = picture([[20, 110, 60, 30], [240, 180, 40, 14], [30, 30, 36, 6]], 24), m = mainColours(p.d, p.w, p.h); assert.ok(m.length >= 3 && m.length <= 6); assert.ok(Math.abs(m.reduce((a, x) => a + x.share, 0) - 1) < 1e-9); assert.ok(m[0].share > 0.5);
  const [r, g, b] = [1, 3, 5].map(i => parseInt(m[0].hex.slice(i, i + 2), 16)); assert.ok(g > r + 40 && g > b + 20, m[0].hex); assert.deepEqual(m, mainColours(p.d, p.w, p.h)); assert.deepEqual(mainColours([], 0, 0), []);
  for (const [r2, g2, b2] of [[12, 200, 90], [255, 255, 255], [0, 0, 0], [250, 10, 10]]) { const l = toLab(r2, g2, b2), hex = hexOf(l[0], Math.hypot(l[1], l[2]), Math.atan2(l[2], l[1])); [1, 3, 5].forEach((i, k) => assert.ok(Math.abs(parseInt(hex.slice(i, i + 2), 16) - [r2, g2, b2][k]) <= 1, hex)); }
});
test('photo colours: every look from every photo can be read, also with the strictest rule, and white words on the bubble too', () => {
  const r = seeded(77);
  for (let i = 0; i < 160; i++) {
    const p = picture(Array.from({ length: 1 + Math.floor(r() * 5) }, () => [r() * 255, r() * 255, r() * 255, 2 + Math.floor(r() * 12)] as [number, number, number, number]), r() * 60, i), m = mainColours(p.d, p.w, p.h);
    for (const need of [4.5, 7]) { for (const k of LOOKS) { const l = lookOf(m, k, need); assert.ok(checks(l).every(c => c.ok), `${k} ${JSON.stringify(l)}`); assert.ok(contrast(l.ink, l.bg) >= need && contrast(l.ink, l.surface) >= need && contrast(l.primary, '#FFFFFF') >= need, `${k} ${need} ${JSON.stringify(l)}`); } const b = bubbleOf(m, need); assert.ok(b.every(c => contrast(c, '#FFFFFF') >= need)); assert.deepEqual(readBubble(bubbleKey(b)), b); }
  }
});
test('photo colours: a black and white photo gets no made-up colour; a changed bubble value is not used', () => {
  const p = picture([[40, 40, 40, 10], [200, 200, 200, 10]], 10), m = mainColours(p.d, p.w, p.h), l = lookOf(m, 'soft'), spread = (h: string) => { const v = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)); return Math.max(...v) - Math.min(...v); }; assert.ok(spread(l.primary) < 26 && spread(l.bg) < 8, JSON.stringify(l)); assert.ok(pair(m).ca < 0.02);
  for (const x of ['photo:#FFFFFF-#FFFFFF', 'photo:#112233', 'photo:red-blue', '', null, 'aqua', 'photo:#112233-#445566;x']) assert.equal(readBubble(x), null);
});
