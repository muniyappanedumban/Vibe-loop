// Speed curve (speedCurve, OFF): a video with one slow place, drawn as a dip on a line. Pure and the same as curve_speed in backend app/render.py (test/clipParts.test.ts).
export type Curve = { slow: number; fast: number; at: number; w: number };
/** The speed at place u (0 to 1) of the clip: 1 = as filmed. */
export function curveSpeed(c: Curve, u: number): number {
  const d = Math.abs(u * 100 - c.at) / c.w; let k = Math.max(0, Math.min(1, (d - 1.6) / (0.55 - 1.6))); k = k * k * (3 - 2 * k);
  return Math.max(0.05, Math.min(4, (c.fast + (c.slow - c.fast) * k) / 100));
}
/** How long a clip of `sec` seconds takes with the curve, cut in the same steps as on the server. */
export function curveLength(c: Curve, sec: number): number { const n = Math.max(4, Math.min(24, Math.floor(sec / 0.12))); let t = 0; for (let i = 0; i < n; i++) t += sec / n / curveSpeed(c, (i + 0.5) / n); return t; }
/** The line for a box of w × h: 4× at the top, 0 at the bottom. */
export function curvePath(c: Curve, w: number, h: number): string { return Array.from({ length: 65 }, (_, i) => `${i ? 'L' : 'M'}${((i / 64) * w).toFixed(1)} ${(h - (curveSpeed(c, i / 64) / 4) * h).toFixed(1)}`).join(''); }
