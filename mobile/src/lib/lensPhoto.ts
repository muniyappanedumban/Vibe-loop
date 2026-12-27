// The faces in a finished photo, found on this phone (ML Kit, nothing is sent), and the photo with its lens as a new JPEG. features.faceLens30 (OFF).
import type { Eyes } from './faceTrack';
import { fromDetector, type Face } from './faceLens';
import { offScreen } from './glBake';
import { madeFrom } from './mineMark';
import { openPic } from './artStage';
import { LENS30, type Lens30, drawLens } from './lens30';
import { Pen } from './pen';
import { type Layer, PenStage } from './penStage';
import { bakeSize } from './beautyCore';
export type Found = { face: Face; eyes: Eyes };
/** What the face finder gives, in our words. */
export const found = (d: any): Found => ({ face: fromDetector(d), eyes: { left: d.leftEyeOpenProbability, right: d.rightEyeOpenProbability } });
let finder: any = null;
/** Largest first, at most three. In the photo's own points. */
export async function facesIn(uri: string): Promise<Found[]> {
  finder ??= require('react-native-vision-camera-face-detector').createImageFaceDetector({ performanceMode: 'accurate', runLandmarks: true, runClassifications: true, minFaceSize: 0.1 });
  const list: any[] = (await finder.detectFaces(uri)) ?? []; return list.map(found).sort((a, b) => b.face.width - a.face.width).slice(0, 3);
}
/** The photo and what the pens drew over it (drawn in a view of W by H), in the photo's size. */
export async function bakeLens(photo: { uri: string; w: number; h: number }, layers: Layer[], W: number, H: number) {
  const { w, h } = bakeSize(photo.w, photo.h); if (!w) throw new Error("This photo's size is unknown"); const src = await openPic(photo.uri);
  const made = await offScreen(w, h, gl => { const st = new PenStage(gl); st.picture(src); st.draw(layers, W, H, w, h, true); return true; }); if (made) madeFrom(made.uri, photo.uri); return made;
}
const COLS = 6, T = 132, WARM = new Set(['cloud', 'reef', 'frost', 'peacock', 'gum', 'confetti', 'echo', 'balloon']); const tiles = new Map<string, Promise<LensTiles | null>>();
/** One small picture with every lens of a list on a drawn face; `at` says which square is whose. */
export type LensTiles = { uri: string; cols: number; rows: number; at: Record<string, number> };
/** The lenses of a row on a drawn face, in one small picture. Made once for each list (the thirty, or the thirty with the newer groups behind them); the page stays
    awake between two of them. A lens that is not in the picture has no square: the row then shows its name, never another lens's drawing. */
export const tileRows = (n: number) => Math.max(1, Math.ceil(n / COLS));
export function lensTiles(list: readonly Lens30[] = LENS30): Promise<LensTiles | null> { const key = list.map(l => l.id).join(','), rows = tileRows(list.length), had = tiles.get(key); if (had) return had; const p = offScreen(COLS * T, rows * T, async gl => {
  const st = new PenStage(gl), layers: Layer[] = [], warm = new Pen(1); for (let i = 0; i < list.length; i++) { const l = list[i], x = (i % COLS) * T, y = Math.floor(i / COLS) * T, pen = new Pen(1); if (i % 3 === 2) await new Promise(r => setTimeout(r, 0));
    const head = { x: x + T / 2, y: y + T * 0.6, rot: 0, z: 1.02, ox: 0, oy: 0, m: 0.9, b: 0, my: 14.5, v: 1 }; pen.fillStyle = ['#D9CCFF', '#FFD9C2', '#C9EFE1', '#FFE9AE', '#CFE3FF'][(i + Math.floor(i / COLS)) % 5]; pen.fillRect(x, y, T, T);
    pen.save(); pen.translate(head.x, head.y); pen.scale(head.z, head.z); pen.ell(0, 62, 34, 30, '#7A5CFF'); pen.box(-8, 20, 16, 20, 4, '#B9794F'); pen.ell(0, -7, 25, 31, '#2A1A22'); pen.ell(0, 0, 21, 27, '#C98A5E'); for (const q of [-1, 1]) pen.ell(q * 9, -1, 2.8, 3.6, '#24121A'); pen.ell(0, 15.5, 5.5, 3.6, '#5B1220'); pen.restore();
    const S = {}; for (let n = WARM.has(l.id) ? 9 : 0; n >= 0; n--) { if (n) warm.reset(); drawLens(n ? warm : pen, l, { t: 3.4 - n / 10, f: 5, S, rnd: Math.random, snap: null, head, W: T, H: T }); } layers.push({ pen, head, size: 1, box: { x, y, w: T, h: T } }); }
  st.draw(layers, COLS * T, rows * T, COLS * T, rows * T); return true; }, 0.9).then(r => (r ? { uri: r.uri, cols: COLS, rows, at: Object.fromEntries(list.map((l, i) => [l.id, i])) } : null)).catch(() => null);
  tiles.set(key, p); void p.then(r => { if (!r) tiles.delete(key); }); return p; }
