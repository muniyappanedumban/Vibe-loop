// Draw & Guess on a 16×16 grid of cells (plain Views; no canvas). The drawer taps cells; the word list is our own.
export const WORDS = ['kite', 'mango', 'auto', 'temple', 'lamp', 'boat', 'tree', 'sun', 'cup', 'fish', 'house', 'star'];
export type Pix = { size: number; on: boolean[] };
export const pixNew = (size = 16): Pix => ({ size, on: Array(size * size).fill(false) });
export const pixToggle = (p: Pix, i: number): Pix => (i < 0 || i >= p.on.length ? p : { ...p, on: p.on.map((v, k) => (k === i ? !v : v)) });
export const pixClear = (p: Pix): Pix => pixNew(p.size);
