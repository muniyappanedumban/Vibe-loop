// Pro camera view (features.proCamera, OFF): the sums behind the level, the light graph and the sound level. Pure, tested. Pictures for the light graph are
// thrown away at once and never leave the phone; the sound is only measured, never kept.
/** How far the phone is tilted to the side, in degrees, 0 = straight, from gravity (either upright or on its side). */
export function tilt(g: { x: number; y: number } | null | undefined): number | null {
  if (!g || !Number.isFinite(g.x) || !Number.isFinite(g.y) || Math.hypot(g.x, g.y) < 3) return null;      // lying flat: no side to be straight to
  let a = (Math.atan2(g.x, -g.y) * 180) / Math.PI; a = ((a % 90) + 90) % 90; return Math.round((a > 45 ? a - 90 : a) * 10) / 10 || 0;
}
export const isLevel = (a: number | null) => a !== null && Math.abs(a) <= 1;
/** 32 bars from dark to bright, the highest is 1. */
export function lightGraph(d: ArrayLike<number>, bars = 32): number[] {
  const n = new Array(bars).fill(0); for (let i = 0; i + 2 < d.length; i += 4) n[Math.min(bars - 1, Math.floor(((d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11 + 1e-6) / 256) * bars))]++;
  const top = Math.max(...n, 1); return n.map(x => x / top);
}
/** A plain word about the light: too much lost in white or in black. */
export function lightWord(d: ArrayLike<number>): 'bright' | 'dark' | 'good' {
  let hi = 0, lo = 0, all = 0; for (let i = 0; i + 2 < d.length; i += 4) { const y = d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11; all++; if (y > 250) hi++; else if (y < 8) lo++; }
  return all && hi / all > 0.12 ? 'bright' : all && lo / all > 0.4 ? 'dark' : 'good';
}
/** The microphone's loudness (−160 … 0 dB) as 0 … 1; from −60 up it shows. */
export const loud = (db: number | undefined) => typeof db === 'number' && Number.isFinite(db) ? Math.max(0, Math.min(1, (db + 60) / 60)) : 0;
export const soundWord = (v: number): 'quiet' | 'good' | 'loud' => (v < 0.35 ? 'quiet' : v > 0.93 ? 'loud' : 'good');
