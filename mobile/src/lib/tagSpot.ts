/** Where a tap landed on a square picture, from 0 to 1 each way. Phones give locationX/Y, a browser offsetX/Y; neither: the centre.
 *  Never NaN or null (the server refuses them). Pure (test/tagSpot.test.ts). */
export function tagSpot(ev: { locationX?: number | null; locationY?: number | null; offsetX?: number | null; offsetY?: number | null } | null | undefined, w: number, h: number = w): { x: number; y: number } {
  const one = (a: unknown, b: unknown, size: number) => {
    const v = typeof a === 'number' && isFinite(a) ? a : typeof b === 'number' && isFinite(b) ? b : null;
    if (v === null || !(size > 0)) return 0.5;
    return Math.max(0, Math.min(1, v / size));
  };
  return { x: one(ev?.locationX, ev?.offsetX, w), y: one(ev?.locationY, ev?.offsetY, h) };
}
