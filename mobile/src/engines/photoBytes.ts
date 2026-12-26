// What the bytes of a photo say: how it must be turned, and its colours in one order. No app code here, so it can be tested alone.

/** How far a JPEG must be turned to stand upright, in degrees: a camera often only writes it down (the note is in the first bytes). Pure (test/engines26p.test.ts). */
export function turnOf(b: Uint8Array): 0 | 90 | 180 | 270 {
  if (b.length < 14 || b[0] !== 0xff || b[1] !== 0xd8) return 0;
  for (let p = 2; p + 10 < b.length && b[p] === 0xff && b[p + 1] !== 0xda; p += 2 + ((b[p + 2] << 8) | b[p + 3])) {
    if (b[p + 1] !== 0xe1 || String.fromCharCode(b[p + 4], b[p + 5], b[p + 6], b[p + 7]) !== 'Exif') continue;
    const t = p + 10, small = b[t] === 0x49, two = (o: number) => (small ? b[o] | (b[o + 1] << 8) : (b[o] << 8) | b[o + 1]), dir = t + (small ? two(t + 4) : two(t + 6)), n = two(dir);
    for (let i = 0; i < n && dir + 14 + i * 12 <= b.length; i++) if (two(dir + 2 + i * 12) === 0x0112) return ({ 3: 180, 4: 180, 5: 90, 6: 90, 7: 270, 8: 270 } as Record<number, 90 | 180 | 270>)[two(dir + 10 + i * 12)] ?? 0;
    return 0;
  }
  return 0;
}
const PLACE: Record<string, [number, number, number, number]> = { RGBA: [0, 1, 2, 4], RGBX: [0, 1, 2, 4], BGRA: [2, 1, 0, 4], BGRX: [2, 1, 0, 4], ARGB: [1, 2, 3, 4], XRGB: [1, 2, 3, 4], ABGR: [3, 2, 1, 4], XBGR: [3, 2, 1, 4], RGB: [0, 1, 2, 3], BGR: [2, 1, 0, 3] };
/** The numbers of a picture in the order red, green, blue, however the phone keeps them. null when it can't be read. */
export function inOrder(d: Uint8Array, w: number, h: number, kind: string): Uint8Array | null { const p = PLACE[kind]; if (!p || d.length < w * h * p[3]) return null; if (kind === 'RGBA') return d; const o = new Uint8Array(w * h * 4), [r, g, b, n] = p; for (let i = 0, j = 0; j < o.length; i += n, j += 4) { o[j] = d[i + r]; o[j + 1] = d[i + g]; o[j + 2] = d[i + b]; o[j + 3] = 255; } return o; }
