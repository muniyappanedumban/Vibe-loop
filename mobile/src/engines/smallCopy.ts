// A smaller copy of a photo in one shape and the right way up, made on the phone, before it is sent (turning photos of a shop, features.spinView). Web, iPhone and Android.
import { openImage } from './nitro';
import { Platform } from 'react-native';
import { mostPoints } from './photoReader';
import { middle } from './spinRules';
import { turnOf } from './photoBytes';

const head = (uri: string): Uint8Array => { try { const { File, FileMode } = require('expo-file-system'), h = new File(uri).open(FileMode.ReadOnly); try { return h.readBytes(65536); } finally { h.close(); } } catch { return new Uint8Array(0); } };
export const forget = (uri: string) => { if (Platform.OS === 'web') { try { URL.revokeObjectURL(uri); } catch { /* gone */ } return; } try { const { File } = require('expo-file-system'), f = new File(uri); if (f.exists) f.delete(); } catch { /* the phone clears its cache itself */ } };

export type Copy = { uri: string; w: number; h: number };
/** `ratio` 0 = as it is. null when this phone can't open the photo: then the photo itself is used. */
export async function smallCopy(uri: string, w0: number, h0: number, side: number, ratio = 0): Promise<Copy | null> {
  if (Platform.OS === 'web') return webCopy(uri, side, ratio).catch(() => null); if (!uri.startsWith('file:') || w0 * h0 > mostPoints(Platform.OS)) return null;
  const made: any[] = []; try {
    let one: any = await openImage(uri); made.push(one); const put = async (f: () => Promise<any>) => { one = await f(); made.push(one); };
    const turn = Platform.OS === 'android' ? turnOf(head(uri)) : 0, k = Math.min(1, side / Math.max(one.width, one.height)); if (k < 1) await put(() => one.resizeAsync(Math.round(one.width * k), Math.round(one.height * k))); if (turn) await put(() => one.rotateAsync(turn));
    const c = middle(one.width, one.height, ratio); if (c.w !== one.width || c.h !== one.height) await put(() => one.cropAsync(c.x, c.y, c.x + c.w, c.y + c.h));
    const path: string = await one.saveToTemporaryFileAsync('jpg', 74); return { uri: path.startsWith('file:') ? path : `file://${path}`, w: one.width, h: one.height };
  } catch { return null; } finally { for (const x of made) try { x?.dispose?.(); } catch { /* gone */ } }
}
async function webCopy(uri: string, side: number, ratio: number): Promise<Copy> {
  const img = await new Promise<HTMLImageElement>((ok, no) => { const i = new (globalThis as any).Image(); i.onload = () => ok(i); i.onerror = no; i.src = uri; }); const c = middle(img.naturalWidth, img.naturalHeight, ratio), k = Math.min(1, side / Math.max(c.w, c.h)), w = Math.max(1, Math.round(c.w * k)), h = Math.max(1, Math.round(c.h * k));
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; cv.getContext('2d')!.drawImage(img, c.x, c.y, c.w, c.h, 0, 0, w, h); const b = await new Promise<Blob | null>(ok => cv.toBlob(ok, 'image/jpeg', 0.76)); if (!b) throw new Error('empty'); return { uri: URL.createObjectURL(b), w, h };
}
/** A small copy of a photo as text (data:image/jpeg;base64,…): for the camera page, and for the phones close by in the nearby chat. */
export async function asText(uri: string, w: number, h: number, side: number): Promise<string | null> {
  const c = await smallCopy(uri, w, h, side); if (!c) return null;
  try {
    if (Platform.OS !== 'web') { const { File } = require('expo-file-system'); return `data:image/jpeg;base64,${await new File(c.uri).base64()}`; }
    const b = await (await fetch(c.uri)).blob(); return await new Promise(ok => { const r = new (globalThis as any).FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => ok(null); r.readAsDataURL(b); });
  } catch { return null; } finally { forget(c.uri); }
}
