// How a message goes away (features.vanishLook, OFF): the bubble as small squares that drift, run down or burn. Pure (test/chatParts.test.ts).
export type Way = 'Dust' | 'Melt' | 'Burn';
export const WAYS: Way[] = ['Dust', 'Melt', 'Burn']; export const LASTS = 1150;
export const chance = (a: number, b: number) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };
/** The squares over a bubble w wide and h high: at most `most`, never smaller than 7. */
export function grid(w: number, h: number, most = 60): { cols: number; rows: number } {
  let s = Math.max(7, Math.sqrt((w * h) / most)); let cols = Math.max(1, Math.round(w / s)), rows = Math.max(1, Math.round(h / s));
  while (cols * rows > most) { s *= 1.06; cols = Math.max(1, Math.round(w / s)); rows = Math.max(1, Math.round(h / s)); } return { cols, rows };
}
export type Crumb = { from: number; to: number; at: number[]; x: number[]; y: number[]; size: number[]; alpha: number[] };
/** One square, at column part kx and row part ky (0 to 1): when it starts and ends (0 to 1 of the whole), and where it is at each of `at`. */
export function crumb(way: Way, kx: number, ky: number, n: number): Crumb {
  const h = chance(n, 3.3), k = way === 'Dust' ? kx : way === 'Melt' ? h * 0.4 : 1 - ky; const from = Math.min(0.75, (k * 0.7 + h * 0.12) / 1.7), to = Math.min(1, (k * 0.7 + h * 0.12 + 0.9) / 1.7);
  const steps = [0, 0.25, 0.5, 0.75, 1], at = steps.map(u => from + (to - from) * u);
  const x = steps.map(u => (way === 'Dust' ? u * u * (26 + h * 52) + Math.sin(u * 7 + h * 9) * 5 * u : way === 'Melt' ? 0 : (h - 0.5) * u * 16));
  const y = steps.map(u => (way === 'Dust' ? -u * u * (14 + h * 46) : way === 'Melt' ? u * u * (60 + chance(Math.round(kx * 20), 3) * 110) : -u * 30 * h));
  return { from, to, at, x, y, size: steps.map(u => (way === 'Dust' ? 1 - u * 0.6 : way === 'Melt' ? 1 + u * 0.2 : 1)), alpha: steps.map(u => 1 - u) };
}
const two = (n: number) => Math.round(n).toString(16).padStart(2, '0');
/** The colour between two #rrggbb. Anything else: the first one. */
export function between(a: string, b: string, u: number): string { const p = (s: string) => (/^#[0-9a-f]{6}/i.test(s) ? [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)) : null); const x = p(a), y = p(b); return x && y ? `#${x.map((v, i) => two(v + (y[i] - v) * u)).join('')}` : a; }
/** What the ring shows: 1 = just read, 0 = gone. */
export const ringPart = (left: number, all: number) => (all > 0 ? Math.max(0, Math.min(1, left / all)) : 0);
