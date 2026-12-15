/** Moving photos (features.movingPhotos, OFF): the short film a phone keeps behind a photo. Plain rules; test/photoExtras.test.ts. */
const FTYP = [0x66, 0x74, 0x79, 0x70];   // "ftyp": the second word of an MP4
/** Where the film starts inside a photo file, or -1. The last one counts: a photo can carry a second picture before it. */
export function filmAt(b: Uint8Array): number {
  if (b[0] !== 0xff || b[1] !== 0xd8) return -1;
  for (let i = b.length - 12; i > 4; i--) {
    if (b[i] !== FTYP[0] || b[i + 1] !== FTYP[1] || b[i + 2] !== FTYP[2] || b[i + 3] !== FTYP[3]) continue;
    const size = b[i - 4] * 0x1000000 + (b[i - 3] << 16) + (b[i - 2] << 8) + b[i - 1];
    if (size >= 12 && size <= 256 && i - 4 + size < b.length && b.length - i > 10_000) return i - 4;
  }
  return -1;
}
/** The name of a photo that can move: the server gives its id this start. null: an ordinary photo. */
export const movingName = (url?: string | null): string | null => /\/media\/(mv[0-9a-f]{24}\.[a-z0-9]{2,5})(?:\?|$)/.exec(url ?? '')?.[1] ?? null;
/** The photo's own link rights, to ask for its film with. */
export const movingQuery = (url: string): string => { const q = url.split('?')[1]; return q ? `?${q.split('&').filter(x => !x.startsWith('w=')).join('&')}` : ''; };
