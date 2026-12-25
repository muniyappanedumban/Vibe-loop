// Collage: any number of photos laid out by itself, another way each time (features.autoCollage, OFF). Pure (test/collagePlan.test.ts).
export type Box = { x: number; y: number; w: number; h: number };
/** The same number gives the same row of values on every phone. */
export function seeded(seed: string) { let h = 1779033703 ^ seed.length; for (let i = 0; i < seed.length; i++) { h = Math.imul(h ^ seed.charCodeAt(i), 3432918353); h = (h << 13) | (h >>> 19); } let a = h >>> 0; return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** One place for each photo: the sheet is cut in two, and each piece again, until there are n. No piece gets thin. */
export function plan(seed: number, n: number, W: number, H: number): Box[] {
  const r = seeded(`${seed}c${n}`); const cut = (x: number, y: number, w: number, h: number, m: number): Box[] => { if (m <= 1) return [{ x, y, w, h }]; const a = Math.max(1, Math.min(m - 1, Math.round(m * (0.35 + r() * 0.3)))), f = Math.min(0.76, Math.max(0.24, a / m + (r() - 0.5) * 0.16)), side = w / h > 0.9 ? true : w / h < 0.55 ? false : r() < 0.5;
    return side ? [...cut(x, y, w * f, h, a), ...cut(x + w * f, y, w * (1 - f), h, m - a)] : [...cut(x, y, w, h * f, a), ...cut(x, y + h * f, w, h * (1 - f), m - a)]; };
  return n > 0 ? cut(0, 0, W, H, n) : [];
}
/** The part of a photo that fills a box: left, top, right and bottom, each 0 to 1. Faces are mostly in the upper half, so a tall photo keeps more of its top. */
export function coverPart(pw: number, ph: number, w: number, h: number): [number, number, number, number] { const k = Math.max(w / pw, h / ph), a = Math.min(1, w / k / pw), b = Math.min(1, h / k / ph); const x = (1 - a) / 2, y = (1 - b) * 0.38; return [x, y, x + a, y + b]; }
