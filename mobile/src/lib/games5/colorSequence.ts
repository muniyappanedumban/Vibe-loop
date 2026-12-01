// Colour Sequence (R51): repeat the growing pattern of 4 colours. Seeded so a replay is the same.
export const COLOURS = ['#E5484D', '#30A46C', '#3E63DD', '#F5D90A'] as const;
export type CS = { seq: number[]; input: number[]; over: boolean; best: number };
function rng(seed: number) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); }
export const csNew = (seed: number): CS => ({ seq: [Math.floor(rng(seed)() * 4)], input: [], over: false, best: 0 });
export function csPress(s: CS, c: number, seed: number): CS {
  if (s.over) return s; const input = [...s.input, c];
  if (s.seq[input.length - 1] !== c) return { ...s, input, over: true };
  if (input.length < s.seq.length) return { ...s, input };
  const r = rng(seed + s.seq.length); return { seq: [...s.seq, Math.floor(r() * 4)], input: [], over: false, best: s.seq.length };
}
