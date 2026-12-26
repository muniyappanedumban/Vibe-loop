// The pure rules of the Friends engines (26 Dec 2026, all OFF): loop code, orbit, moment, recap, deck, audio room, map areas, avatar with moods.
import test from 'node:test';
import assert from 'node:assert/strict';
import { BITS, DISC, DOT, LINE, POINTS, codeBits, codePath, codeRead, greyOf, place, readLoop } from '../src/lib/loopCode';
import { back, boxH, cardsOf, clock, fitAll, flick, holder, keepPulls, loud, mayOpen, metresPx, onRing, pulled, radius, roundSec, seatAt, secsLeft, speaks, stageH, together, WEEK } from '../src/lib/friendRules';
import { areaOf, coarse, outgoing } from '../src/lib/orbitPos';
import { world } from '../src/lib/cityMap';
import { COLOURS, EXTRAS, FIRST, HAIRS, LOOKS, MOODS, SKINS, cleanYou, drawYou, faceAt, nextOf, surpriseYou } from '../src/lib/moods';

const rnd = (seed: number) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
/** A photo of the code: turned, moved, a little tilted, soft, noisy, with smudges over it and any ground behind. */
function photo(text: string, o: { size?: number; s?: number; turn?: number; dx?: number; dy?: number; ground?: number; ink?: number; dot?: number; noise?: number; smudge?: number; soft?: number; flat?: number; seed?: number } = {}) {
  const n = o.size ?? 256, bits = codeBits(text), s = o.s ?? (n * 0.42) / DISC, t = o.turn ?? 0, r = rnd(o.seed ?? 7), g = new Float32Array(n * n), hide: [number, number, number][] = [];
  while (o.smudge && hide.length < o.smudge) { const a = r() * 6.283, q = 44 + r() * 50; hide.push([Math.cos(a) * q, Math.sin(a) * q, 9 + r() * 13]); }
  const lit = (x: number, y: number) => { const R = Math.hypot(x, y); if (R > DISC) return o.ground ?? 150; if (hide.some(h => Math.hypot(h[0] - x, h[1] - y) < h[2])) return 128; if (Math.hypot(x, y + DOT) < 3.6) return o.dot ?? 140; if (R < 34) return 120;
    const k = Math.round((R - 46) / 10.5); if (k < 0 || k > 4 || Math.abs(R - 46 - k * 10.5) > LINE / 2) return 250; const a = ((Math.atan2(y, x) + Math.PI / 2) / (2 * Math.PI) + 1) % 1 * 48; const i = Math.floor(a); if (bits[k * 48 + i]) return o.ink ?? 50;
    const near = a - i < 0.5 ? (i + 47) % 48 : (i + 1) % 48; const [px, py] = place(k * 48 + near); return bits[k * 48 + near] && Math.hypot(px - x, py - y) < LINE / 2 ? o.ink ?? 50 : 250; };
  const c = Math.cos(-t), d = Math.sin(-t); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const X = (x - n / 2 - (o.dx ?? 0)) / s, Y = (y - n / 2 - (o.dy ?? 0)) / (s * (o.flat ?? 1)); g[y * n + x] = lit(X * c - Y * d, X * d + Y * c) + (r() - 0.5) * (o.noise ?? 0); }
  let q = g; for (let k = 0; k < (o.soft ?? 1); k++) { const e = new Float32Array(n * n); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0, m = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const a = x + i, b = y + j; if (a >= 0 && b >= 0 && a < n && b < n) { v += q[b * n + a]; m++; } } e[y * n + x] = v / m; } q = e; }
  return Uint8Array.from(q, v => Math.max(0, Math.min(255, v)));
}

test('a loop code gives its letters back, also from any ten clean points', () => {
  for (const s of ['ABCD2345', 'maya', 'Z', '99999999']) { const b = codeBits(s); assert.equal(b.length, BITS); assert.equal(codeRead(b), s);
    const r = rnd(3); for (let k = 0; k < 20; k++) { const on = Int8Array.from(b); const gone = Array.from({ length: POINTS }, (_, i) => i).sort(() => r() - 0.5).slice(0, 20); gone.forEach(i => { on[i * 8 + (k % 8)] = -1; }); assert.equal(codeRead(on), s); on[[...Array(POINTS).keys()].find(i => !gone.includes(i))! * 8] = -1; assert.equal(codeRead(on), null); } }
  const wrong = codeBits('maya'); wrong[5] ^= 1; assert.equal(codeRead(wrong), null); assert.equal(codeRead(codeBits('')), null); assert.equal(codeRead(new Int8Array(BITS)), null);
  const p = codePath(codeBits('ABCD2345')); assert.match(p, /^(M-?[\d.]+ -?[\d.]+(A[\d.]+ [\d.]+ 0 0 1 -?[\d.]+ -?[\d.]+){2})+$/); assert.ok(!/NaN/.test(codePath(Array(240).fill(1))));
});

test('the camera reads it turned, small, moved, soft, noisy, tilted and partly covered', () => {
  const T = 'KX7MPQ42'; const cases: Parameters<typeof photo>[1][] = [{}, { turn: 0.3 }, { turn: -1.4 }, { turn: 3.1 }, { s: 0.75 }, { s: 1.2, dx: 6, dy: -9 }, { dx: -22, dy: 18, turn: 0.2, s: 0.9 }, { noise: 60, soft: 2 }, { ground: 235, ink: 25, dot: 110 }, { ground: 60, ink: 40 }, { smudge: 4 }, { smudge: 7, turn: 0.15, noise: 25 }, { flat: 0.97, turn: 0.1 }, { size: 340, s: 1.1, dx: 12 }];
  const slow: number[] = []; for (const c of cases) { const n = c?.size ?? 256, t = Date.now(); assert.equal(readLoop(photo(T, c), n, n), T, JSON.stringify(c)); slow.push(Date.now() - t); }
  assert.ok(Math.max(...slow) < 3000, String(slow));
  for (const seed of [1, 2, 3]) { const r = rnd(seed); assert.equal(readLoop(Uint8Array.from({ length: 65536 }, () => r() * 255), 256, 256), null); } assert.equal(readLoop(new Uint8Array(65536).fill(200), 256, 256), null);
  assert.equal(readLoop(photo(T, { smudge: 7 }), 256, 256, 0), null);      // the admin asks for a clean code
  assert.deepEqual([...greyOf([255, 255, 255, 255, 0, 0, 0, 255, 255, 0, 0, 255], 3, 1)], [255, 0, 76]);
});

test('close friends circle near, and a tap wears off in a week', () => {
  assert.equal(radius(1), 46); assert.equal(radius(0), 112); assert.ok(roundSec(46, 80)! < roundSec(112, 80)!); assert.equal(roundSec(60, 0), null);
  const a = onRing(0, 100); assert.deepEqual([a.x, a.y], [198, 192]);
  assert.equal(pulled(0.5, undefined, 1e12), 0.5); assert.equal(pulled(0.5, 1e12, 1e12), 0.8); assert.equal(pulled(0.9, 1e12, 1e12), 1); assert.ok(Math.abs(pulled(0.5, 1e12, 1e12 + WEEK / 2) - 0.65) < 1e-9); assert.equal(pulled(0.5, 1e12, 1e12 + WEEK), 0.5);
  assert.deepEqual(keepPulls({ a: 1e12, b: 1e12 - WEEK * 2 }, 1e12), { a: 1e12 });
});

test('moment, recap and deck', () => {
  assert.equal(secsLeft(1000, 120, 1000), 120); assert.equal(secsLeft(1000, 120, 500_000), 0); assert.equal(clock(125), '2:05'); assert.ok(boxH(1) === 78 && boxH(12) < 78 && boxH(12) > 40);
  const r = { made: 3, people: [], minutes: 0, messages: 0, vibe: null, peak: null }; assert.deepEqual(cardsOf(r), ['made']); assert.deepEqual(cardsOf({ ...r, people: [{ id: 'a', name: 'A', hue: 1, part: 1 }], messages: 4, vibe: 'night' }), ['made', 'people', 'time', 'vibe']);
  assert.ok(Math.abs(back(0)) < 1e-9 && back(1) === 1 && back(5) === 1 && back(0.7) > 1);
  assert.equal(flick(80, 70), 1); assert.equal(flick(-80, 70), -1); assert.equal(flick(60, 70), 0); assert.equal(flick(40, 70, 1.2), 1); assert.equal(flick(40, 70, -1.2), 0); assert.equal(flick(20, 70, 3), 0);
});

test('audio room: rings, turns and seats', () => {
  assert.equal(loud(0), 0); assert.ok(loud(0.05) < loud(0.5) && loud(2) === 1); assert.ok(speaks(loud(0.15), 35) && !speaks(loud(0.01), 35));
  const s = (id: string, muted: boolean, hand = false) => ({ id, muted, hand }); assert.equal(holder([s('b', false), s('a', true)]), 'b'); assert.equal(holder([s('a', true)]), null);
  assert.ok(!mayOpen('a', [s('a', true, true), s('b', false)])); assert.ok(mayOpen('a', [s('a', true, true), s('c', true, true)])); assert.ok(!mayOpen('c', [s('a', true, true), s('c', true, true)])); assert.ok(mayOpen('a', [s('a', true), s('b', true)])); assert.ok(!mayOpen('a', [s('a', true), s('b', true, true)]));
  for (const n of [1, 2, 3, 4, 5, 6]) { const p = Array.from({ length: n }, (_, i) => seatAt(i, n)); assert.equal(new Set(p.map(q => `${q.x},${q.y}`)).size, n); assert.ok(p.every(q => q.y + 40 <= stageH(n) + 14)); if (n % 2) assert.equal(p[n - 1].x, 110); }
});

test('friend map: only an area leaves the phone', () => {
  const p = { lat: 13.08268, lng: 80.27072 }; for (const m of [100, 350, 900]) { const a = areaOf(p, m); assert.deepEqual(areaOf(a, m), a); const far = Math.hypot((a.lat - p.lat) * 111_320, (a.lng - p.lng) * 111_320 * Math.cos(p.lat * Math.PI / 180)); assert.ok(far <= m * 1.1 * 0.7072 + 1, `${m}: ${far}`); }
  assert.deepEqual(areaOf({ lat: 13.0827, lng: 80.2708 }, 350), areaOf({ lat: 13.0826, lng: 80.2707 }, 350));      // who moves a few steps sends the same
  assert.deepEqual(outgoing(p, [{ precision: 'approx' }]), coarse(p)); assert.deepEqual(outgoing(p, [{ precision: 'approx', area: 350 }, { precision: 'approx' }]), areaOf(p, 350)); assert.deepEqual(outgoing(p, [{ precision: 'approx', area: 350 }, { precision: 'precise' }]), p); assert.equal(outgoing(p, []), null);
  const g = together([{ id: 'a', x: 0, y: 0 }, { id: 'b', x: 20, y: 0 }, { id: 'c', x: 90, y: 0 }]); assert.deepEqual(g.map(x => x.length), [2, 1]);
  const f = fitAll([{ lat: 13, lng: 80 }, { lat: 13.2, lng: 80.3 }], 320, 380, world); assert.ok(f.z > 6 && f.z < 13); assert.equal(fitAll([p], 320, 380, world).z, 15); assert.ok(Math.abs(metresPx(1000, 0, 15) - 209.3) < 1);
});

test('the avatar can be drawn in all its looks and moods', () => {
  assert.equal(LOOKS, 3840); const ok = /^[MLCQAHVZmlcqahvz\d\s.-]+$/;
  for (const hair of HAIRS) for (const extra of EXTRAS) for (const mood of MOODS) for (const t of [0, 0.05, 1.3, 9]) { const p = drawYou({ hair, colour: 3, skin: 1, extra, mood }, faceAt(mood, t)); assert.ok(p.body.length === 4 && p.front.length > 9); for (const x of [...p.back, ...p.body, ...p.front]) { assert.match(x.d, ok); assert.ok(!/NaN/.test(x.d) && (x.f || x.s)); } }
  assert.deepEqual(cleanYou(null), FIRST); assert.deepEqual(cleanYou({ hair: 'Bun', colour: 99, skin: -1, extra: 'Hat', mood: 'Calm' }), { ...FIRST, hair: 'Bun', mood: 'Calm' });
  const r = rnd(5); for (let k = 0; k < 50; k++) { const y = surpriseYou(r); assert.deepEqual(cleanYou(y), y); } assert.equal(surpriseYou(() => 0.9999999).colour, COLOURS.length - 1); assert.equal(nextOf(HAIRS, 'Headscarf'), 'Long'); assert.equal(SKINS.length, 5);
});
