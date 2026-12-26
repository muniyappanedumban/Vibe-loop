// The two engines that listen (owner yes 26 Dec 2026): swara practice and sound alerts. Everything is made here from numbers; no recording is used.
import test from 'node:test';
import assert from 'node:assert/strict';
import { HEAR_RATE as R, loud, pieces, pitch, strengths } from '../src/engines/hear.ts';
import { against, begin, follow, lesson, LESSONS, nameOf, RAGAS, report, saOf, sung, type Raga, type Sing } from '../src/engines/swaraRules.ts';
import { seeded } from '../src/engines/core.ts';

/** A voice: a hum with high notes and a little breath; `f` may move while it sings. */
const voice = (sec: number, f: (t: number) => number, v = 0.2, seed = 1) => { const r = seeded(seed), x = new Float32Array(Math.round(sec * R)); let ph = 0; for (let i = 0; i < x.length; i++) { ph += 2 * Math.PI * f(i / R) / R; x[i] = v * (Math.sin(ph) + 0.55 * Math.sin(2 * ph) + 0.4 * Math.sin(3 * ph) + 0.2 * Math.sin(4 * ph)) + (r() - 0.5) * 0.02; } return x; };
test('the height of a voice is right to a few hundredths of a half tone, from a deep man to a child, and quiet or breath gives none', () => {
  for (const f of [82, 98, 131, 164.8, 220, 261.6, 330, 440, 587, 880]) { const p = pitch(voice(0.2, () => f, 0.2, f).subarray(0, 1024)); assert.ok(p, String(f)); assert.ok(Math.abs(1200 * Math.log2(p!.f / f)) < 12, `${f} ${p!.f}`); assert.ok(p!.sure > 0.7); }
  const r = seeded(3); assert.equal(pitch(Float32Array.from({ length: 1024 }, () => (r() - 0.5) * 0.3)), null, 'breath'); assert.equal(pitch(new Float32Array(1024)), null);
});
test('buffers of any size and rate become even pieces', () => {
  for (const rate of [16_000, 48_000, 44_100]) { const got: Float32Array[] = [], feed = pieces(1024, 512, x => got.push(x.slice())), n = rate, x = Float32Array.from({ length: n }, (_, i) => Math.sin(2 * Math.PI * 440 * i / rate) * 0.3); for (let i = 0; i < n; i += 777) feed(x.subarray(i, Math.min(n, i + 777)), rate); assert.ok(got.length >= 28 && got.length <= 31, `${rate} ${got.length}`); assert.equal(new Set(got).size, got.length); const p = pitch(got[10]); assert.ok(Math.abs(p!.f - 440) < 2, `${rate} ${p!.f}`); }
  const s = strengths(voice(0.1, () => 1000).subarray(0, 1024)); let top = 0; s.forEach((v, i) => { if (v > s[top]) top = i; }); assert.ok(Math.abs(top * R / 1024 - 1000) < 16); assert.ok(Math.abs(loud(Float32Array.from({ length: 100 }, () => 0.5)) - 0.5) < 1e-6);
});
const steps = (n: number[], raga: Raga) => n.map(s => nameOf(s, 'south')).join(' ') + raga.slice(0, 0);
test('lessons: the first stairs of both traditions, with a dot for the high Sa', () => {
  assert.equal(steps(lesson('stairs', 'mayamalavagowla').map(x => x.semi), 'mayamalavagowla'), 'Sa Ri₁ Ga₃ Ma₁ Pa Da₁ Ni₃ Ṡa Ṡa Ni₃ Da₁ Pa Ma₁ Ga₃ Ri₁ Sa'); assert.equal(lesson('stairs', 'mohanam').map(x => nameOf(x.semi, 'north')).join(' '), 'Sa Re Ga Pa Dha Ṡa Ṡa Dha Pa Ga Re Sa'); assert.equal(nameOf(-1, 'south'), 'Ṇi₃');
  assert.equal(lesson('sarali2', 'shankarabharanam').slice(0, 16).map(x => nameOf(x.semi, 'north')).join(' '), 'Sa Re Sa Re Sa Re Ga Ma Sa Re Ga Ma Pa Dha Ni Ṡa'); for (const l of LESSONS) for (const r of Object.keys(RAGAS) as Raga[]) { const n = lesson(l.id, r); assert.ok(n.length >= 10 && n.length <= 72 && n.every(x => x.semi >= 0 && x.semi <= 12), `${l.id} ${r}`); assert.equal(n[n.length - 1].semi, 0); }
});
/** Sings a lesson, each note `off` hundredths beside, and gives what the page saw. */
const sing = (raga: Raga, sa: number, off: (i: number) => number, oct = 0): Sing => { const notes = lesson('stairs', raga); let s = begin(); for (let guard = 0; s.at < notes.length && guard < 400; guard++) { const i = s.at, f = sa * 2 ** (oct + (notes[i].semi * 100 + off(i)) / 1200), x = voice(0.064, () => f, 0.2, guard); s = follow(s, pitch(x)?.f ?? null, sa, notes, 'normal', 64); } return s; };
test('singing: right notes go on quickly, a voice an octave higher counts the same, a flat Ga is found and named', () => {
  const notes = lesson('stairs', 'mayamalavagowla'), a = sing('mayamalavagowla', 146.83, () => 0); assert.equal(a.done.length, 16); assert.equal(report(a, notes).share, 1); assert.deepEqual(report(a, notes).weak, []); assert.equal(report(sing('mayamalavagowla', 146.83, () => 0, 1), notes).share, 1);
  const flat = report(sing('mayamalavagowla', 146.83, i => (notes[i].semi === 4 ? -28 : 0)), notes); assert.equal(flat.share, 1); assert.equal(flat.weak[0].semi, 4); assert.equal(flat.weak[0].dir, 'low'); assert.equal(flat.weak[0].n, 2);
  const wrong = sing('mayamalavagowla', 146.83, i => (i === 3 ? 90 : 0)); assert.equal(wrong.done[3].near, false); assert.equal(wrong.done.length, 16, 'after a while it goes on'); let q = begin(); for (let i = 0; i < 100; i++) q = follow(q, null, 146.83, notes, 'normal', 64); assert.equal(q.at, 0, 'it waits for the singer');
  assert.ok(Math.abs(against(146.83 * 2, 146.83, 0).off) < 1 && against(146.83 * 2, 146.83, 0).octave === 1);
});
test('Sa is found from a held note; the lesson can be heard first and is in tune', () => {
  assert.ok(Math.abs(saOf(Array.from({ length: 20 }, (_, i) => 205 + i % 3))! - 207.65) < 0.1); assert.equal(saOf([200, 201]), null); const n = lesson('stairs', 'kalyani'), x = sung(n, 146.83, R); assert.ok(x.every(v => Math.abs(v) <= 0.5)); for (const i of [0, 3, 7]) { const p = pitch(x.subarray(Math.round((i * 0.5 + 0.1) * R), Math.round((i * 0.5 + 0.1) * R) + 1024))!; assert.ok(Math.abs(1200 * Math.log2(p.f / (293.66 * 2 ** (n[i].semi / 12)))) < 12, `${i} ${p.f}`); }
});

// ---------------------------------------------------------------- sound alerts
import { alike, ALERTS, Ear, HOP, learn, SIZE, type Alert, type Print } from '../src/engines/alerts.ts';
import { render } from '../src/engines/calmRules.ts';
import { RATE } from '../src/engines/core.ts';
const quiet = (sec: number, seed = 5) => { const r = seeded(seed); return Float32Array.from({ length: Math.round(sec * R) }, () => (r() - 0.5) * 0.006); };
const chain = (...p: Float32Array[]) => { const o = new Float32Array(p.reduce((a, x) => a + x.length, 0)); let at = 0; for (const x of p) { o.set(x, at); at += x.length; } return o; };
const tone = (f: number, sec: number, v: number, fall = 0) => Float32Array.from({ length: Math.round(sec * R) }, (_, i) => v * Math.sin(2 * Math.PI * f * i / R) * Math.exp(-fall * i / R) * Math.min(1, i / 60, (sec * R - i) / 60));
const mix = (...p: Float32Array[]) => p[0].map((v, i) => p.reduce((a, x) => a + (x[i] ?? 0), 0));
const again = (n: number, make: (i: number) => Float32Array) => chain(...Array.from({ length: n }, (_, i) => make(i)));
const hiss = (sec: number, v: number, seed = 2) => { const r = seeded(seed); let a = 0, b = 0; return Float32Array.from({ length: Math.round(sec * R) }, (_, i) => { const x = r() * 2 - 1, y = x - a; a = x; const z = (y + b) / 2 - b * 0.4; b = y; return v * z * Math.min(1, i / 2000); }); };
const rich = (f: number, sec: number, v: number) => Float32Array.from({ length: Math.round(sec * R) }, (_, i) => { let y = 0; for (let k = 1; k <= 9; k++) y += Math.sin(2 * Math.PI * f * k * i / R) / k ** 0.6; return v * y * 0.4 * Math.min(1, i / 160, (sec * R - i) / 160); });
const thump = (seed: number) => { const r = seeded(seed); return Float32Array.from({ length: Math.round(0.28 * R) }, (_, i) => (0.5 * Math.sin(2 * Math.PI * 180 * i / R) + 0.3 * Math.sin(2 * Math.PI * 410 * i / R) + (r() - 0.5) * 0.3) * Math.exp(-i / R * 45)); };
const cry = (i: number) => chain(voice(0.9, t => 380 + 110 * Math.sin(t * 3.4) + 12 * Math.sin(t * 40), 0.16, i + 9), quiet(0.45, i));
const SOUNDS: Record<Exclude<Alert, 'own' | 'loud'>, Float32Array> = {
  smoke: again(3, () => chain(again(3, () => chain(tone(3150, 0.5, 0.3), quiet(0.5))), quiet(1))), cooker: hiss(2.2, 0.35), bell: chain(tone(659.3, 0.55, 0.3, 4), tone(523.3, 0.9, 0.3, 4)), knock: again(4, i => thump(i + 1)), horn: rich(415, 0.8, 0.25), baby: again(5, cry) };
const listen = (x: Float32Array, want: readonly Alert[] = ALERTS, own: Print[] = []): Alert[] => { const e = new Ear(want, own), out: Alert[] = []; for (let i = 0; i + SIZE <= x.length; i += HOP) { const k = e.hear(x.slice(i, i + SIZE)); if (k) out.push(k); } return out; };
test('sound alerts: each of the six sounds is known, once, and by its own name', () => {
  const all = ALERTS.filter(a => a !== 'loud' && a !== 'own'); for (const [k, x] of Object.entries(SOUNDS)) { const got = listen(chain(quiet(2.5), x, quiet(2)), all); assert.equal(got[0], k, `${k}: ${got.join()}`); assert.ok(got.every(g => g === k), `${k}: ${got.join()}`); assert.ok(got.length <= 2); }
  assert.deepEqual(listen(chain(quiet(2.5), SOUNDS.bell, quiet(2)), ['knock']), [], 'only what the person asked for');
});
test('sound alerts: talking, a murmur, rain, a tanpura, a fan and a song are not alarms', async () => {
  const talk = again(14, i => { const r = seeded(i + 1); return chain(voice(0.16 + r() * 0.2, t => 120 + 60 * r() + 30 * Math.sin(t * 9), 0.12, i), quiet(0.05 + r() * 0.12, i)); }), at16 = (x: Float32Array) => Float32Array.from({ length: Math.floor(x.length * R / RATE) }, (_, i) => x[Math.floor(i * RATE / R)]); const all = ALERTS.filter(a => a !== 'own' && a !== 'loud');
  const song = again(16, i => voice(0.3, () => 220 * 2 ** ([0, 2, 4, 5, 7, 5, 4, 2][i % 8] / 12), 0.15, i)); const fan = mix(tone(100, 12, 0.03), Float32Array.from(quiet(12), v => v * 6));
  for (const [n, x] of Object.entries({ talk, song, fan, rain: at16(await render('rain')), market: at16(await render('market')), tanpura: chain(at16(await render('tanpura')), at16(await render('tanpura'))), river: at16(await render('river')) })) assert.deepEqual(listen(chain(x, x), all), [], n);
});
test("sound alerts: one's own bell is learnt from ringing it, and another bell is not taken for it", () => {
  const mine = (v: number, seed: number) => chain(quiet(1.6, seed), mix(tone(880, 0.7, v, 3), tone(1320, 0.7, v * 0.6, 5)), tone(740, 0.5, v, 4), quiet(1.4, seed)), other = chain(quiet(1.6), tone(1500, 0.3, 0.3, 6), tone(1150, 0.3, 0.3, 6), tone(1500, 0.6, 0.3, 6), quiet(1.4)); const cut = (x: Float32Array) => { const o: Float32Array[] = []; for (let i = 0; i + SIZE <= x.length; i += HOP) o.push(x.slice(i, i + SIZE)); return o; };
  const p = learn(cut(mine(0.3, 1))); assert.ok(p && p.length === 320); assert.ok(JSON.stringify(p).length < 2600, 'small enough to keep on the phone'); assert.deepEqual(listen(mine(0.12, 8), ['own'], [p!]), ['own'], 'quieter, on another day'); assert.deepEqual(listen(other, ['own'], [p!]), []); assert.ok(alike(p!, p!) > 0.999); assert.equal(learn(cut(quiet(4))), null);
});
test('sound alerts: something very loud is shown too, and the same sound is not told again at once', () => {
  const bang = rich(150, 0.4, 0.9); assert.deepEqual(listen(chain(quiet(2), bang, quiet(1), bang, quiet(1)), ['loud']), ['loud']); assert.equal(listen(chain(quiet(2), bang, quiet(9), bang, quiet(1)), ['loud']).length, 2);
});
