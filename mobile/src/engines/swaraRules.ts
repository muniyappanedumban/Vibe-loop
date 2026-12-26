// Swara practice (features.swaraTutor, OFF; owner yes 26 Dec 2026): the voice as a line beside Sa Ri Ga Ma Pa Da Ni, and how far a note was too low or too high.
// The first lessons of both traditions, which belong to nobody. Pure (test/engines26h.test.ts).
export const NAMES = { south: ['Sa', 'Ri₁', 'Ri₂', 'Ga₂', 'Ga₃', 'Ma₁', 'Ma₂', 'Pa', 'Da₁', 'Da₂', 'Ni₂', 'Ni₃'], north: ['Sa', 're', 'Re', 'ga', 'Ga', 'Ma', 'Má', 'Pa', 'dha', 'Dha', 'ni', 'Ni'] } as const;
export type School = keyof typeof NAMES;
/** The steps of a raga above Sa, in half tones. */
export const RAGAS = { mayamalavagowla: [0, 1, 4, 5, 7, 8, 11], shankarabharanam: [0, 2, 4, 5, 7, 9, 11], kalyani: [0, 2, 4, 6, 7, 9, 11], mohanam: [0, 2, 4, 7, 9], hindolam: [0, 3, 5, 8, 10], bhairavi: [0, 1, 3, 5, 7, 8, 10] } as const satisfies Record<string, readonly number[]>;
export type Raga = keyof typeof RAGAS;
export const RAGA_NAME: Record<Raga, { south: string; north: string }> = { mayamalavagowla: { south: 'Mayamalavagowla', north: 'Bhairav' }, shankarabharanam: { south: 'Shankarabharanam', north: 'Bilawal' }, kalyani: { south: 'Kalyani', north: 'Yaman' }, mohanam: { south: 'Mohanam', north: 'Bhupali' }, hindolam: { south: 'Hindolam', north: 'Malkauns' }, bhairavi: { south: 'Hanumatodi', north: 'Bhairavi' } };
/** A lesson in degrees of the raga: 0 is Sa, the last one + 1 is the high Sa, -1 the note under Sa. */
const up = (n: number) => Array.from({ length: n + 1 }, (_, i) => i), stairs = (n: number) => [...up(n), ...up(n).reverse()];
const runs = (n: number, k: number) => { const a = Array.from({ length: n - k + 2 }, (_, i) => Array.from({ length: k }, (_x, j) => i + j)).flat(); return [...a, ...a.map(x => n - x)]; };
export const LESSONS = [
  { id: 'stairs', level: 1, make: stairs }, { id: 'pairs', level: 1, make: (n: number) => stairs(n).flatMap(x => [x, x]) }, { id: 'sarali2', level: 2, make: (n: number) => { const a = [0, 1, 0, 1, 0, 1, 2, 3, ...up(n)]; return [...a, ...a.map(x => n - x)]; } },
  { id: 'sarali3', level: 2, make: (n: number) => { const a = [0, 1, 2, 0, 1, 2, 0, 1, ...up(n)]; return [...a, ...a.map(x => n - x)]; } }, { id: 'threes', level: 2, make: (n: number) => runs(n, 3) }, { id: 'fours', level: 3, make: (n: number) => runs(n, 4) } ] as const;
export type LessonId = typeof LESSONS[number]['id'];
export type Note = { semi: number };      // half tones above Sa, 12 for the high Sa
export function lesson(id: LessonId, raga: Raga): Note[] { const r = RAGAS[raga], l = LESSONS.find(x => x.id === id) ?? LESSONS[0]; return l.make(r.length).map(d => ({ semi: r[((d % r.length) + r.length) % r.length] + 12 * Math.floor(d / r.length) })); }
/** Ri₁ or re, with a dot above for the high octave and below for the low one. */
export const nameOf = (semi: number, s: School) => { const o = Math.floor(semi / 12), n = NAMES[s][((semi % 12) + 12) % 12]; return o ? `${n[0]}${o > 0 ? '\u0307' : '\u0323'}${n.slice(1)}`.normalize('NFC') : n; };
/** The heights people name in India: one kattai is C, one and a half C sharp. */
export const SA = [['1', 130.81], ['1½', 138.59], ['2', 146.83], ['2½', 155.56], ['3', 164.81], ['4', 174.61], ['4½', 185], ['5', 196], ['5½', 207.65], ['6', 220], ['6½', 233.08], ['7', 246.94]] as const;
export const centsFrom = (f: number, sa: number) => 1200 * Math.log2(f / sa);
/** The Sa that fits a voice: the held note, moved to the nearest key, in the voice's own octave. */
export function saOf(fs: number[]): number | null { const l = fs.filter(f => f > 60 && f < 900).sort((a, b) => a - b); if (l.length < 8) return null; const m = l[l.length >> 1], semi = Math.round(12 * Math.log2(m / 130.81)); return 130.81 * 2 ** (semi / 12); }
/** The nearest note, whatever octave a voice takes: a man, a woman and a child sing the same lesson. `off` is in hundredths of a half tone, minus for too low. */
export function against(f: number, sa: number, want: number): { off: number; octave: number } { const c = centsFrom(f, sa) - want * 100, octave = Math.round(c / 1200); return { off: c - octave * 1200, octave }; }
export const HOW = { easy: 55, normal: 35, strict: 20 } as const;
export type How = keyof typeof HOW;
export type Done = { off: number; near: boolean }; export type Sing = { at: number; held: number; quiet: number; offs: number[]; done: Done[]; oct: number | null };
export const begin = (): Sing => ({ at: 0, held: 0, quiet: 0, offs: [], done: [], oct: null });
/** One piece of sound, `ms` long. The lesson waits for the singer: a note counts when it was held near enough for a third of a second, and after eight seconds of trying it goes on. */
export function follow(s: Sing, f: number | null, sa: number, notes: Note[], how: How, ms: number): Sing {
  if (s.at >= notes.length) return s; if (f === null) return { ...s, quiet: s.quiet + ms, held: Math.max(0, s.held - ms / 2) };
  const a = against(f, sa, notes[s.at].semi), good = Math.abs(a.off) <= HOW[how] && (s.oct === null || a.octave === s.oct || Math.abs(a.off) > 600), offs = [...s.offs, a.off].slice(-240), held = good ? s.held + ms : Math.max(0, s.held - ms);
  const next = (near: boolean): Sing => { const l = offs.slice(-10).sort((x, y) => x - y); return { at: s.at + 1, held: 0, quiet: 0, offs: [], done: [...s.done, { off: Math.round(l[l.length >> 1]), near }], oct: near ? a.octave : s.oct }; };
  if (held >= 330) return next(true); if (offs.length * ms >= 8000) return next(false); return { ...s, held, quiet: 0, offs };
}
/** What to say at the end: how many notes were near, and which notes tend to go wrong and in which direction. */
export function report(s: Sing, notes: Note[]): { share: number; weak: { semi: number; dir: 'low' | 'high'; n: number }[] } {
  const by = new Map<number, number[]>(); s.done.forEach((d, i) => { const k = ((notes[i].semi % 12) + 12) % 12; by.set(k, [...(by.get(k) ?? []), d.off]); }); const weak = [...by].map(([semi, l]) => ({ semi, avg: l.reduce((a, b) => a + b, 0) / l.length, n: l.length })).filter(x => Math.abs(x.avg) >= 15).sort((a, b) => Math.abs(b.avg) - Math.abs(a.avg)).slice(0, 3);
  return { share: s.done.length ? s.done.filter(d => d.near).length / s.done.length : 0, weak: weak.map(w => ({ semi: w.semi, dir: w.avg < 0 ? 'low' as const : 'high' as const, n: w.n })) };
}
/** The lesson as sound, to hear it first: a reed with soft high notes. */
export function sung(notes: Note[], sa: number, rate: number, each = 0.5): Float32Array {
  const n = Math.round(each * rate), out = new Float32Array(n * notes.length + Math.round(rate * 0.2)); notes.forEach((x, i) => { const f = sa * (sa < 165 ? 2 : 1) * 2 ** (x.semi / 12), w = 2 * Math.PI * f / rate; for (let k = 0; k < n; k++) { const e = Math.min(1, k / 400, (n - k) / 900); out[i * n + k] += 0.2 * e * (Math.sin(w * k) + 0.5 * Math.sin(2 * w * k) + 0.3 * Math.sin(3 * w * k) + 0.14 * Math.sin(4 * w * k) + 0.1 * Math.sin(5 * w * k)); } }); return out;
}
