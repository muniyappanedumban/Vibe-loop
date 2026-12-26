// Calm sounds (features.calmSounds, OFF; owner yes 26 Dec 2026): rain, a tin roof, the sea, a temple bell, a tanpura and more, to mix for sleep, work or prayer.
// Every sound is worked out on the phone from numbers: nothing is recorded, downloaded or taken from anybody, so it works without a network. Pure (test/engines26c.test.ts).
import { RATE, seeded } from './core';

export const SOUNDS = ['rain', 'tin', 'sea', 'river', 'wind', 'night', 'birds', 'bells', 'tanpura', 'fire', 'market', 'train'] as const;
export type Calm = typeof SOUNDS[number];
/** The length of each loop in seconds. They all differ, so two sounds never meet in the same way twice while a person listens. */
export const LONG: Record<Calm, number> = { rain: 7, tin: 8, sea: 13, river: 7.7, wind: 17, night: 9.3, birds: 19, bells: 23, tanpura: 4.8, fire: 11, market: 14, train: 7.2 };
/** How loud the finished loop is. A bell needs room above its middle, rain doesn't. */
const LOUD: Record<Calm, number> = { rain: 0.1, tin: 0.09, sea: 0.12, river: 0.09, wind: 0.1, night: 0.05, birds: 0.05, bells: 0.08, tanpura: 0.09, fire: 0.07, market: 0.08, train: 0.11 };
/** From off to strong: a tap goes one step on. */
export const STEPS_UP = [0, 0.3, 0.6, 1] as const;
export type Mix = Partial<Record<Calm, number>>;
export const nextLevel = (v: number | undefined): number => { const i = STEPS_UP.findIndex(x => x >= (v ?? 0) - 0.01); return STEPS_UP[(Math.max(0, i) + 1) % STEPS_UP.length]; };
/** Ready mixes, each with three sounds at most. */
export const MIXES = { monsoon: { rain: 1, tin: 0.6, night: 0.3 }, temple: { bells: 0.6, tanpura: 0.6, birds: 0.6 }, beach: { sea: 1, wind: 0.3 }, sleeper: { train: 1, rain: 0.3 }, study: { river: 0.6, wind: 0.3 }, village: { fire: 0.6, night: 0.6, tanpura: 0.3 } } as const satisfies Record<string, Mix>;
export type MixName = keyof typeof MIXES;
/** A mix with only the sounds the admin allows, never empty strings of nothing. */
export const allowed = (m: Mix, may: readonly string[]): Mix => Object.fromEntries(Object.entries(m).filter(([k, v]) => (SOUNDS as readonly string[]).includes(k) && may.includes(k) && typeof v === 'number' && v > 0).map(([k, v]) => [k, Math.min(1, v as number)]));
export const sameMix = (a: Mix, b: Mix) => SOUNDS.every(k => Math.abs((a[k] ?? 0) - (b[k] ?? 0)) < 0.01);
/** How loud everything is, `left` milliseconds before the timer ends: the last half minute goes down slowly. */
export const fade = (left: number | null, slow = 30_000) => (left === null ? 1 : Math.max(0, Math.min(1, left / slow)) ** 1.5);
/** What a person may choose for the timer, in minutes, up to the admin's hours. */
export const timers = (hours: number): number[] => { const top = Math.max(1, Math.min(12, hours)) * 60, l = [15, 30, 60, 120, 240, 480, 720].filter(m => m <= top); return l.includes(top) ? l : [...l, top].sort((a, b) => a - b); };

type Put = (at: number, sec: number, f: (i: number) => number) => void;
type Voice = { bed?: (i: number) => number; drops?: [at: number, sec: number, f: (i: number) => number][] };
const W = 2 * Math.PI / RATE, soft = (f: number) => 1 - Math.exp(-W * f);
/** Lets only the low part through. */
const low = (f: number) => { const a = soft(f); let y = 0; return (x: number) => (y += a * (x - y)); };
/** Rings at one height, like a bottle or a throat. */
const ring = (f: number, wide: number) => { const r = Math.exp(-Math.PI * wide / RATE); let a = 2 * r * Math.cos(W * f), y1 = 0, y2 = 0; const b = r * r, g = 1 - r; return { go: (x: number) => { const y = g * x + a * y1 - b * y2; y2 = y1; y1 = y; return y; }, move: (h: number) => { a = 2 * r * Math.cos(W * h); } }; };
/** A tone that gets quieter: two numbers a step, no sine to work out. */
const tone = (f: number, quiet: number, from = 0) => { const k = 2 * Math.cos(W * f), d = Math.exp(-quiet / RATE); let a = Math.sin(from - W * f), b = Math.sin(from), e = 1; return () => { const y = b * e; const c = k * b - a; a = b; b = c; e *= d; return y; }; };
/** A whistle that slides from one height to another. */
const slide = (f1: number, f2: number, sec: number, shake = 0) => { const n = sec * RATE; let ph = 0; return (i: number) => { const t = i / n; ph += W * (f1 + (f2 - f1) * t + shake * Math.sin(2 * Math.PI * 28 * i / RATE)); return Math.sin(ph) * Math.sin(Math.PI * Math.min(1, t)) ** 0.8; }; };

/** What each sound is made of: a bed that goes on all the time, and drops that fall into it. */
const MAKE: Record<Calm, (n: number, r: () => number) => Voice> = {
  rain: (n, r) => { const hum = low(700), top = low(6800); return { bed: () => { const x = r() * 2 - 1; return top(x - hum(x)); }, drops: Array.from({ length: Math.round(n / RATE * 34) }, () => { const f = 1500 + r() * 3200, a = 0.25 + r() ** 3 * 2.4, t = tone(f, 190); return [r() * n, 0.03, () => a * t()]; }) }; },
  tin: (n, r) => { const dull = low(1300), M = [610, 985, 1490, 2230, 3180]; return { bed: () => dull(r() * 2 - 1) * 0.6, drops: Array.from({ length: Math.round(n / RATE * 26) }, () => { const a = 0.3 + r() ** 2 * 2.2, two = [0, 1, 2].map(() => tone(M[Math.floor(r() * 5)] * (0.97 + r() * 0.06), 38 + r() * 50)); return [r() * n, 0.1, i => a * (two[0]() + two[1]() * 0.6 + two[2]() * 0.4 + (i < 40 ? (r() - 0.5) * 0.8 : 0))]; }) }; },
  sea: (n, r) => { let y = 0, z = 0; const wave = (i: number, part: number) => { const t = (i / n * 2 + part) % 1; return t < 0.28 ? (t / 0.28) ** 2 : ((1 - t) / 0.72) ** 1.7; }; return { bed: i => { const e = 0.12 + 0.88 * wave(i % n, 0), a = soft(260 + 2400 * e); y += a * (r() * 2 - 1 - y); z += 0.5 * (y - z); return z * e * 2.4 + y * 0.12; } }; },
  river: (n, r) => { const a = low(1500), b = low(260); return { bed: () => { const y = a(r() * 2 - 1); return y - b(y); }, drops: Array.from({ length: Math.round(n / RATE * 11) }, () => { const f = 380 + r() * 760, s = 0.03 + r() * 0.06, g = slide(f, f * (1.4 + r() * 0.5), s), v = 0.35 + r() * 0.8; return [r() * n, s, i => v * g(i)]; }) }; },
  wind: (n, r) => { const deep = ring(420, 120), high = ring(900, 160), under = low(300); let e = 0.5; return { bed: i => { if (i % 64 === 0) { const t = 2 * Math.PI * (i % n) / n; e = 0.5 + 0.28 * Math.sin(3 * t) + 0.2 * Math.sin(5 * t + 1); deep.move(300 + 420 * e); high.move(760 + 640 * e); } const x = r() * 2 - 1; return deep.go(x) * e * 9 + high.go(x) * e * e * 3 + under(x) * 0.35; } }; },
  night: (n, r) => { const far = low(900), out: Voice['drops'] = []; for (const [f, gap, v, from] of [[4310, 0.62, 1, 0.1], [4870, 0.93, 0.55, 0.4], [3950, 1.55, 0.35, 0.8]] as const) for (let k = 0; k < Math.floor(n / RATE / gap); k++) for (let p = 0; p < 4; p++) { const g = slide(f, f * 0.995, 0.017); out.push([(from + k * (n / RATE / Math.floor(n / RATE / gap)) + p * 0.031) * RATE, 0.017, i => v * g(i)]); }
    for (const at of [2.1, 2.5, 6.4]) { const g = tone(210, 9), h = tone(425, 11); out.push([at * RATE, 0.24, i => 0.8 * (g() + 0.5 * h()) * (0.5 + 0.5 * Math.sin(i * W * 34)) * Math.min(1, i / 300)]); } return { bed: () => far(r() * 2 - 1) * 0.12, drops: out }; },
  birds: (n, r) => { const air = low(1200), out: Voice['drops'] = []; const say = (at: number, f1: number, f2: number, s: number, v: number, shake = 0) => { const g = slide(f1, f2, s, shake); out.push([at * RATE, s, i => v * g(i)]); };
    for (let k = 0; k < 5; k++) { const at = 1 + k * 1.15, up = 1 + k * 0.045; say(at, 880 * up, 1010 * up, 0.24, 0.8); say(at + 0.27, 1120 * up, 1480 * up, 0.42, 0.9); }      // a koel: each call a little higher
    for (let k = 0; k < 6; k++) { let at = 8 + k * 1.7 + r(); for (let c = 0; c < 3 + r() * 4; c++) { const f = 3000 + r() * 1700; say(at, f, f * (0.75 + r() * 0.5), 0.05 + r() * 0.05, 0.35 + r() * 0.25); at += 0.11 + r() * 0.05; } }
    for (const at of [7.2, 13.4, 16.1]) [1900, 2350, 2100, 2700].forEach((f, i) => say(at + i * 0.17, f, f * 1.06, 0.14, 0.45, 60)); return { bed: () => air(r() * 2 - 1) * 0.05, drops: out }; },
  bells: () => ({ drops: ([[0.2, 208, 1], [8.9, 208, 0.7], [15.6, 311, 0.55]] as const).flatMap(([at, f, v]) => [[0.5, 0.5, 0.45], [1, 1, 0.6], [1.004, 0.7, 0.6], [1.19, 0.55, 0.9], [1.5, 0.35, 1.3], [2, 0.6, 1.2], [2.67, 0.3, 2], [3.01, 0.25, 2.6], [4.17, 0.18, 4], [5.4, 0.12, 6]].map(([k, a, q]) => { const g = tone(f * k, q); return [at * RATE, Math.min(11, 6.5 / q), (i: number) => v * a * g() * Math.min(1, i / 40)] as [number, number, (i: number) => number]; })) }),
  // four strings one after another, each with its high notes opening later than its low ones: that is the sound of the thread under the string
  tanpura: () => ({ drops: ([[0, 196.0], [1.2, 261.63], [2.35, 261.63], [3.5, 130.81]] as const).flatMap(([at, f]) => Array.from({ length: 13 }, (_, h) => { const k = h + 1, g = tone(f * k, 0.75 + 0.05 * k), late = 1 / (0.012 * k * RATE + 60), v = 1 / k ** 0.55 * (f * k < 9000 ? 1 : 0); return [at * RATE, 3.6, (i: number) => v * g() * (1 - Math.exp(-i * late)) * Math.min(1, (3.6 * RATE - i) / 9000)] as [number, number, (i: number) => number]; })) }),
  fire: (n, r) => { const deep = low(170), hiss = low(1100); let e = 0.5; return { bed: i => { if (i % 128 === 0) e += (r() - 0.5) * 0.12 + (0.5 - e) * 0.02; const x = r() * 2 - 1; return deep(x) * 3.2 * (0.6 + e) + hiss(x) * 0.16; }, drops: Array.from({ length: Math.round(n / RATE * 9) }, () => { const big = r() < 0.12, s = big ? 0.03 : 0.004 + r() * 0.01, v = big ? 3 : 0.5 + r() * 1.6, g = ring(1500 + r() * 3000, 900); return [r() * n, s, i => v * 4 * g.go(r() * 2 - 1) * Math.exp(-i / (s * RATE) * 4)]; }) }; },
  // many people far away: no word can be understood, because there is none
  market: (n, r) => { const say = Array.from({ length: 5 }, (_, k) => ({ f: 105 + k * 31, a: ring(480 + k * 60, 110), b: ring(1100 + k * 150, 160), ph: r(), e: 0, to: 0, until: 0 })), wall = low(1500), mud = low(260); const bed = (i: number) => { let y = 0; for (const s of say) { if (i >= s.until) { s.to = r() < 0.62 ? 0.4 + r() * 0.6 : 0; s.until = i + (0.09 + r() * 0.17) * RATE; s.a.move(380 + r() * 460); s.b.move(950 + r() * 900); s.f = s.f * 0.7 + 0.3 * (100 + r() * 150); } s.e += 0.0009 * (s.to - s.e); s.ph += s.f / RATE; let p = 0; if (s.ph >= 1) { s.ph -= 1; p = 1; } const x = p * 22 + (r() - 0.5) * 0.5; y += (s.a.go(x) * 9 + s.b.go(x) * 7) * s.e; } const x = wall(y); return x - mud(x) * 0.6; };
    const tring = (at: number): NonNullable<Voice['drops']> => [0, 0.16].map(d => { const g = tone(2140, 9), h = tone(2960, 12); return [(at + d) * RATE, 0.45, i => 0.35 * (g() + 0.6 * h()) * (0.55 + 0.45 * Math.sin(i * W * 26))]; }); return { bed, drops: [...tring(3.1), ...tring(9.8)] }; },
  train: (n, r) => { const deep = low(150), hum = low(750), out: Voice['drops'] = []; for (let k = 0; k < 8; k++) for (const [d, v] of [[0, 1], [0.13, 0.75], [0.38, 0.85], [0.51, 0.65]]) { const g = tone(88, 26), h = tone(410, 60), c = low(1700); out.push([(k * n / RATE / 8 + d) * RATE, 0.16, i => v * (2.2 * g() + 0.5 * h() + c(r() * 2 - 1) * 1.6 * Math.exp(-i / 300)) * Math.min(1, i / 30)]); }
    return { bed: i => { const x = r() * 2 - 1; return deep(x) * 3.4 * (0.85 + 0.15 * Math.sin(2 * Math.PI * 8 * (i % n) / n)) + hum(x) * 0.35; }, drops: out }; },
};
/** One loop. It asks for a pause again and again, so a page stays quick while the sound is worked out. A bed goes over into its own start, and what rings past the end goes on at the start: nobody hears where the loop begins. */
export async function render(k: Calm, pause: () => Promise<void> = async () => {}): Promise<Float32Array> {
  const n = Math.round(LONG[k] * RATE), out = new Float32Array(n), v = MAKE[k](n, seeded(26 + SOUNDS.indexOf(k))), over = Math.round(RATE * 0.6); let work = 0; const rest = async (more: number) => { work += more; if (work > 9000) { work = 0; await pause(); } };
  if (v.bed) { const head = new Float32Array(over); for (let i = 0; i < n + over; i++) { const x = v.bed(i); if (i < over) head[i] = x; else if (i < n) out[i] = x; else { const t = (i - n) / over; out[i - n] = x * Math.cos(t * Math.PI / 2) + head[i - n] * Math.sin(t * Math.PI / 2); } if (i % 3000 === 0) await rest(3000); } }
  const put: Put = (at, sec, f) => { const m = Math.min(n, Math.round(sec * RATE)), from = Math.round(at) % n; let j = from; for (let i = 0; i < m; i++) { out[j] += f(i) * Math.min(1, (m - i) / 60); if (++j === n) j = 0; } };
  for (const [at, sec, f] of v.drops ?? []) { put(at, sec, f); await rest(sec * RATE); }
  let sum = 0; for (const x of out) sum += x * x; let g = LOUD[k] / (Math.sqrt(sum / n) || 1), top = 0; for (const x of out) top = Math.max(top, Math.abs(x)); if (top * g > 0.92) g = 0.92 / top; for (let i = 0; i < n; i++) out[i] *= g; return out;
}
/** The whole mix as one piece of sound, for saving or posting. It comes in and goes out slowly. */
export function mixdown(parts: { one: Float32Array; v: number }[], seconds: number): Float32Array {
  const n = Math.round(seconds * RATE), out = new Float32Array(n), edge = RATE; for (const { one, v } of parts) for (let i = 0, j = 0; i < n; i++) { out[i] += one[j] * v; if (++j === one.length) j = 0; }
  let top = 0; for (const x of out) top = Math.max(top, Math.abs(x)); const g = top > 0.95 ? 0.95 / top : 1; for (let i = 0; i < n; i++) out[i] *= g * Math.min(1, i / edge, (n - 1 - i) / edge); return out;
}
