// Reads photos of this phone one after another in a small size (Make space, features.spaceSaver; colours from a photo). Any kind of photo the phone itself can open, also those of an iPhone. Each one is let go before the next comes.
import { Platform } from 'react-native';
import { readPhoto, type Pixels } from '../lib/glBake';

/** A photo of more points than this is left out: opening it could take all the memory of the phone. */
export const mostPoints = (os: string) => (os === 'ios' ? 50_000_000 : 17_000_000);
const PLACE: Record<string, [number, number, number, number]> = { RGBA: [0, 1, 2, 4], RGBX: [0, 1, 2, 4], BGRA: [2, 1, 0, 4], BGRX: [2, 1, 0, 4], ARGB: [1, 2, 3, 4], XRGB: [1, 2, 3, 4], ABGR: [3, 2, 1, 4], XBGR: [3, 2, 1, 4], RGB: [0, 1, 2, 3], BGR: [2, 1, 0, 3] };
/** The numbers of a picture in the order red, green, blue, however the phone keeps them. null when it can't be read. */
export function inOrder(d: Uint8Array, w: number, h: number, kind: string): Uint8Array | null { const p = PLACE[kind]; if (!p || d.length < w * h * p[3]) return null; if (kind === 'RGBA') return d; const o = new Uint8Array(w * h * 4), [r, g, b, n] = p; for (let i = 0, j = 0; j < o.length; i += n, j += 4) { o[j] = d[i + r]; o[j + 1] = d[i + g]; o[j + 2] = d[i + b]; o[j + 3] = 255; } return o; }
export async function smallPhoto(uri: string, w0: number, h0: number, most: number): Promise<Pixels | null> {
  if (Platform.OS === 'web') return readPhoto(uri, w0, h0, most).catch(() => null); if (!uri.startsWith('file:') || !w0 || !h0 || w0 * h0 > mostPoints(Platform.OS)) return null; let big: any = null, one: any = null;
  try { const { loadImage } = require('react-native-nitro-image'); big = await loadImage({ filePath: uri }); const k = Math.min(1, most / Math.max(big.width, big.height)), w = Math.max(1, Math.round(big.width * k)), h = Math.max(1, Math.round(big.height * k)); one = await big.resizeAsync(w, h); const r = await one.toRawPixelDataAsync(), d = inOrder(new Uint8Array(r.buffer), r.width, r.height, r.pixelFormat); return d ? { d, w: r.width, h: r.height } : null; }
  catch { return null; } finally { for (const x of [one, big]) try { x?.dispose?.(); } catch { /* gone */ } }
}
