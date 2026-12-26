// Owner 2 Dec (R52): more looks for photos and videos: Movie, Slow Zoom, Soft Blur, Portrait Blur (Cinematic, Portrait and Old Reel
// already exist as lenses, so they are not added twice). They are lens keys like every other look: the person picks one in the
// Darkroom editor, the admin turns each on or off in "Allowed lenses" (User app settings), and the new ones start OFF.
// Pure, so test/lensFx.test.ts covers it.
import { defOf, lookStyle } from './filterCatalog';
import { newLook } from './newLooks';
export const NEW_LENSES = ['movie', 'zoomin', 'softblur', 'portraitblur'] as const;
export type LensFx = { blur?: number; portrait?: boolean; zoom?: boolean };
/** What a look does to the media itself (the overlay is drawn separately by LensOverlay). Blur is real on photos; on a playing
 *  video the overlay stands in, since a live video can't be blurred without a native module. */
export function lensFx(lens?: string | null): LensFx {
  const key = lens?.split('@')[0]; const n = newLook(key, false); if (n) return n.fx === 'blur' ? { blur: 6 } : n.fx === 'portrait' ? { blur: 10, portrait: true } : n.fx === 'zoom' ? { zoom: true } : {};
  switch (key) {
    case 'softblur': return { blur: 6 };
    case 'portraitblur': return { blur: 10, portrait: true };
    case 'zoomin': return { zoom: true };
    default: { const d = defOf(key); const b = d ? lookStyle(d, 1).blurRadius : 0; return b > 0 ? { blur: b } : {}; }
  }
}
/** Blur looks are real only on photos; the editor doesn't offer them for a video (vibeloop4 NIT: never promise what isn't done). */
export const PHOTO_ONLY = new Set(['softblur', 'portraitblur', 'lksoftfocus', 'lkportrait']);
export const offeredFor = (key: string, kind?: string) => kind !== 'video' || !PHOTO_ONLY.has(key);
/** Slow Zoom: 1 → 1.12 over 6 s and back; none when the person asked for less motion. */
export const ZOOM = { from: 1, to: 1.12, ms: 6000 } as const;
/** The sharp window Portrait Blur keeps in focus (fractions of the frame): the centre, where a face usually is. */
export const PORTRAIT_WINDOW = { left: 0.18, top: 0.1, width: 0.64, height: 0.72 } as const;
