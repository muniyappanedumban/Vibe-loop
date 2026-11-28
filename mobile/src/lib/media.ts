// One media picker for the whole app (V7-MEDIA): posts, Blinks, Flicks, Moods, chat, comments and profile.
// Gallery (multi-select photo + video) or camera (photo / record), with friendly limit errors, then a tray hook
// that uploads each item through the resumable uploader with per-item progress, retry, remove and replace.
import { useCallback, useRef, useState } from 'react';
import * as ImagePicker from 'expo-image-picker';
import { MAX_UPLOAD, UploadFile, uploadMedia } from './uploads';
import { limit } from './config';
import { pickerQuality } from './uploadQuality';

export type PickedMedia = UploadFile & { kind: 'image' | 'video'; durationSec?: number; width?: number; height?: number };
export type PickOpts = {
  allow?: 'all' | 'images' | 'videos';
  /** gallery only: how many items may be picked at once (1 = single) */
  max?: number;
  /** video length cap in seconds (defaults to the chat limit) */
  maxVideoSec?: number;
  /** native crop at pick time (single photo only), e.g. [1, 1] for avatars */
  aspect?: [number, number];
};

export const MAX_VIDEO_SEC = 60;
const IMG_EXT = ['jpg', 'jpeg', 'png', 'webp', 'gif']; const VID_EXT = ['mp4', 'mov', 'webm'];

function toPicked(a: ImagePicker.ImagePickerAsset, maxVid: number, maxBytes: number): PickedMedia {
  const isVideo = a.type === 'video' || (a.mimeType ?? '').startsWith('video/');
  const durationSec = isVideo && a.duration ? a.duration / 1000 : undefined;  // expo-image-picker reports ms
  if (isVideo && durationSec && durationSec > maxVid + 0.5) throw new Error(`Videos can be up to ${maxVid} seconds — trim it first`);
  if ((a.fileSize ?? 0) > maxBytes) throw new Error(`Files can be up to ${Math.round(maxBytes / 1048576)} MB`);
  const raw = (a.fileName || a.uri.split('/').pop() || '').split('?')[0]; let ext = (raw.split('.').pop() || '').toLowerCase();
  if (isVideo && !VID_EXT.includes(ext)) ext = 'mp4';
  if (!isVideo && !IMG_EXT.includes(ext)) ext = 'jpg';  // quality < 1 re-encodes to JPEG
  const base = raw.includes('.') ? raw.slice(0, raw.lastIndexOf('.')) : raw || (isVideo ? 'video' : 'photo');
  const mime = isVideo ? (ext === 'mov' ? 'video/quicktime' : ext === 'webm' ? 'video/webm' : 'video/mp4') : ext === 'png' ? 'image/png' : ext === 'webp' ? 'image/webp' : ext === 'gif' ? 'image/gif' : 'image/jpeg';
  return { uri: a.uri, name: `${base.slice(0, 80) || 'media'}.${ext}`, mime, size: a.fileSize ?? 0, kind: isVideo ? 'video' : 'image', durationSec, width: a.width, height: a.height };
}

/** Opens the gallery or camera and returns 0..max items. Throws a friendly Error for permission / too-long / too-big. */
export async function pickMany(source: 'gallery' | 'camera', o: PickOpts = {}): Promise<PickedMedia[]> {
  const allow = o.allow ?? 'all'; const max = source === 'camera' ? 1 : Math.max(1, o.max ?? 1);
  const mediaTypes: ImagePicker.MediaType[] = allow === 'all' ? ['images', 'videos'] : [allow];
  if (source === 'camera') { const p = await ImagePicker.requestCameraPermissionsAsync(); if (!p.granted) throw new Error('Camera permission is off — turn it on in Settings'); }
  else { const p = await ImagePicker.requestMediaLibraryPermissionsAsync(); if (!p.granted) throw new Error('Photo access is off — turn it on in Settings'); }
  const maxVid = o.maxVideoSec ?? limit('chatVideoMaxSec', MAX_VIDEO_SEC); const maxBytes = Math.min(MAX_UPLOAD, limit('fileMaxMB', MAX_UPLOAD / 1048576) * 1048576);
  const crop = !!o.aspect && max === 1 && allow === 'images';
  const opts: ImagePicker.ImagePickerOptions = { mediaTypes, quality: 0.85, ...pickerQuality(), videoMaxDuration: maxVid, allowsMultipleSelection: max > 1, selectionLimit: max > 1 ? max : undefined, orderedSelection: max > 1, allowsEditing: crop, aspect: crop ? o.aspect : undefined };
  const r = source === 'camera' ? await ImagePicker.launchCameraAsync(opts) : await ImagePicker.launchImageLibraryAsync(opts);
  if (r.canceled || !r.assets?.length) return [];
  return r.assets.slice(0, max).map(a => toPicked(a, maxVid, maxBytes));
}

/** Single pick (kept for existing callers). Null when cancelled. */
export async function pickMedia(source: 'gallery' | 'camera', allow: 'all' | 'images' | 'videos' = 'all', o: Omit<PickOpts, 'allow' | 'max'> = {}): Promise<PickedMedia | null> {
  return (await pickMany(source, { ...o, allow, max: 1 }))[0] ?? null;
}

// ---------- Darkroom edits (non-destructive; the original upload is never changed) ----------
export type Aspect = 'orig' | '1:1' | '4:5' | '16:9' | '9:16';
export const ASPECTS: { key: Aspect; label: string; ar?: number }[] = [
  { key: 'orig', label: 'Original' }, { key: '1:1', label: 'Square', ar: 1 }, { key: '4:5', label: 'Portrait', ar: 4 / 5 },
  { key: '16:9', label: 'Wide', ar: 16 / 9 }, { key: '9:16', label: 'Tall', ar: 9 / 16 }];
/** Editor state for one item. cx/cy = centre of the crop (0..1 of the rotated source), zoom 1..3. */
export type MediaEdit = { aspect: Aspect; zoom: number; cx: number; cy: number; rotate: 0 | 90 | 180 | 270; flip: boolean; filter: string; light: number };
export const NO_EDIT: MediaEdit = { aspect: 'orig', zoom: 1, cx: 0.5, cy: 0.5, rotate: 0, flip: false, filter: 'none', light: 0 };
/** What the API stores in canvas.photos[i] (and what viewers render). */
export type ApiEdit = { rotate: number; flip: boolean; aspect?: Aspect; crop?: { x: number; y: number; w: number; h: number }; filter?: string; light?: number; srcAr?: number };

export const rotatedAr = (w?: number, h?: number, rotate = 0) => { const ar = w && h ? w / h : 1; return rotate % 180 ? 1 / ar : ar; };
/** Crop rectangle (0..1 of the rotated source) for an edit; null = the whole frame. */
export function cropOf(e: MediaEdit, srcAr: number): ApiEdit['crop'] | null {
  const target = ASPECTS.find(a => a.key === e.aspect)?.ar ?? srcAr;
  let cw = 1, ch = 1; if (target >= srcAr) ch = srcAr / target; else cw = target / srcAr;
  cw /= e.zoom; ch /= e.zoom;
  if (cw >= 0.999 && ch >= 0.999) return null;
  const x = Math.min(Math.max(e.cx - cw / 2, 0), 1 - cw), y = Math.min(Math.max(e.cy - ch / 2, 0), 1 - ch);
  const r = (v: number) => Math.round(v * 10000) / 10000;
  return { x: r(x), y: r(y), w: r(cw), h: r(ch) };
}
export const isNoEdit = (e?: MediaEdit | null) => !e || (e.aspect === 'orig' && e.zoom === 1 && e.rotate === 0 && !e.flip && (e.filter === 'none' || !e.filter) && !e.light);
export function toApiEdit(e: MediaEdit | undefined | null, w?: number, h?: number): ApiEdit | null {
  if (!e || isNoEdit(e)) return null;
  const srcAr = rotatedAr(w, h, e.rotate); const crop = cropOf(e, srcAr);
  return { rotate: e.rotate, flip: e.flip, aspect: e.aspect, ...(crop ? { crop } : {}), ...(e.filter && e.filter !== 'none' ? { filter: e.filter } : {}), ...(e.light ? { light: Math.round(e.light * 100) / 100 } : {}), srcAr: Math.round(srcAr * 10000) / 10000 };
}

/** Back from a stored edit to editor state (crop centre/zoom recovered from the crop rectangle). */
export function fromApiEdit(a?: ApiEdit | null): MediaEdit | undefined {
  if (!a) return undefined;
  const aspect = (a.aspect ?? 'orig') as Aspect; const srcAr = a.srcAr ?? 1; const target = ASPECTS.find(x => x.key === aspect)?.ar ?? srcAr;
  const baseW = target >= srcAr ? 1 : target / srcAr; const c = a.crop;
  return { aspect, zoom: c ? Math.max(1, Math.min(3, baseW / c.w)) : 1, cx: c ? c.x + c.w / 2 : 0.5, cy: c ? c.y + c.h / 2 : 0.5, rotate: ((a.rotate ?? 0) % 360) as MediaEdit['rotate'], flip: !!a.flip, filter: a.filter ?? 'none', light: a.light ?? 0 };
}
export type TrayItem = { id: string; file: PickedMedia; status: 'ready' | 'uploading' | 'done' | 'failed'; progress: number; url?: string; error?: string; edit?: MediaEdit };
let seq = 0; const nid = () => `m${Date.now().toString(36)}${(seq++).toString(36)}`;

/** Selected media before publish: add / remove / replace / move, then uploadAll() with per-item progress and retry. */
export function useMediaTray(max = 10) {
  const [items, setItems] = useState<TrayItem[]>([]); const ref = useRef(items); ref.current = items;
  const patch = (id: string, p: Partial<TrayItem>) => setItems(xs => xs.map(x => (x.id === id ? { ...x, ...p } : x)));
  const add = useCallback((files: PickedMedia[]) => setItems(xs => [...xs, ...files.map(file => ({ id: nid(), file, status: 'ready' as const, progress: 0 }))].slice(0, max)), [max]);
  /** Already-uploaded media (editing a published post): kept as done, can still be edited, reordered, replaced or removed. */
  const addRemote = useCallback((list: { url: string; uri: string; kind: 'image' | 'video'; edit?: MediaEdit; width?: number; height?: number }[]) =>
    setItems(list.map(m => ({ id: nid(), file: { uri: m.uri, name: m.url.split('/').pop() ?? 'media', mime: m.kind === 'video' ? 'video/mp4' : 'image/jpeg', size: 0, kind: m.kind, width: m.width, height: m.height }, status: 'done' as const, progress: 1, url: m.url, edit: m.edit })).slice(0, max)), [max]);
  const remove = useCallback((id: string) => setItems(xs => xs.filter(x => x.id !== id)), []);
  /** Swap one item for an already-uploaded server photo (magic filters, #329): it posts as-is, no re-upload. */
  const swapRemote = useCallback((id: string, url: string, uri: string) => setItems(xs => xs.map(x => (x.id === id ? { ...x, file: { ...x.file, uri, mime: 'image/jpeg', name: url.split('/').pop() ?? 'magic.jpg' }, status: 'done' as const, progress: 1, url, edit: undefined } : x))), []);
  const replace = useCallback((id: string, file: PickedMedia) => setItems(xs => xs.map(x => (x.id === id ? { id: x.id, file, status: 'ready', progress: 0, edit: x.edit } : x))), []);
  const move = useCallback((id: string, dir: -1 | 1) => setItems(xs => { const i = xs.findIndex(x => x.id === id); const j = i + dir; if (i < 0 || j < 0 || j >= xs.length) return xs; const c = [...xs]; [c[i], c[j]] = [c[j], c[i]]; return c; }), []);
  const clear = useCallback(() => setItems([]), []);
  const setEdit = useCallback((id: string, edit: MediaEdit) => setItems(xs => xs.map(x => (x.id === id ? { ...x, edit } : x))), []);
  /** Copy size, rotation, filter and light to every item (each keeps its own crop position). */
  const editAll = useCallback((e: MediaEdit) => setItems(xs => xs.map(x => ({ ...x, edit: { ...(x.edit ?? NO_EDIT), aspect: e.aspect, zoom: e.zoom, rotate: e.rotate, flip: e.flip, filter: e.filter, light: e.light } }))), []);
  /** Per-item edits for the API (null where unedited); null when nothing is edited at all. */
  const apiEdits = (): (ApiEdit | null)[] | null => { const l = ref.current.map(x => toApiEdit(x.edit, x.file.width, x.file.height)); return l.some(Boolean) ? l : null; };
  const uploadOne = async (it: TrayItem): Promise<string> => {
    if (it.url) return it.url;
    patch(it.id, { status: 'uploading', progress: 0, error: undefined });
    try { const r = await uploadMedia(it.file.uri, it.file.mime, it.file.name, p => patch(it.id, { progress: p })); patch(it.id, { status: 'done', progress: 1, url: r.url }); return r.url; }
    catch (e: any) { patch(it.id, { status: 'failed', error: e?.message ?? 'Upload failed' }); throw e; }
  };
  /** Uploads everything not yet uploaded (in order). Throws on the first failure; finished items are kept for the retry. */
  const uploadAll = useCallback(async (): Promise<string[]> => { const out: string[] = []; for (const it of ref.current) out.push(await uploadOne(it)); return out; }, []);
  const retry = useCallback((id: string) => { const it = ref.current.find(x => x.id === id); return it ? uploadOne(it) : Promise.resolve(''); }, []);
  const progress = items.length ? items.reduce((a, x) => a + (x.status === 'done' ? 1 : x.progress), 0) / items.length : 0;
  return { items, add, addRemote, remove, swapRemote, replace, move, clear, setEdit, editAll, apiEdits, uploadAll, retry, progress, full: items.length >= max, max };
}
