// One media picker for the whole app (V7-MEDIA): posts, Blinks, Flicks, Moods, chat, comments and profile.
// Gallery (multi-select photo + video) or camera (photo / record), with friendly limit errors, then a tray hook
// that uploads each item through the resumable uploader with per-item progress, retry, remove and replace.
import { takeHeld } from './givenFiles';
import { useRef, useState } from 'react';
import { makeTray, type TraySnapshot } from './tray';
import * as ImagePicker from 'expo-image-picker';
import { currentUploadMax, UploadFile, uploadMedia } from './uploads';
import { limit, useConfig, t as $t } from './config';
import { Platform } from 'react-native';
import { File, Paths } from 'expo-file-system';
import { requireOptionalNativeModule } from 'expo';
import { smaller, type Shrinker } from './smallPhoto';
import { smallerVideos, type VideoShrinker } from './smallVideo';
import { opening } from './ownWindow';
import { askShot, ownShot, useShot } from './snapShot'; import { snapOn } from './snapFirst';
import { offInSettings } from './permission';
import { askEachOn, askQuality, originalQuality, pickerQuality } from './uploadQuality';
import { filmAt } from './movingPhoto';
import { call } from './api';

export type PickedMedia = UploadFile & { kind: 'image' | 'video'; durationSec?: number; width?: number; height?: number; /** the short film the phone kept with this photo (movingPhotos) */ film?: string; moving?: 'on' | 'sound'; /** a drawn person on a clear ground */ clear?: boolean };
export type PickOpts = {
  /** camera only: open the front camera (a selfie, L1284) */
  front?: boolean;
  allow?: 'all' | 'images' | 'videos';
  /** gallery only: how many items may be picked at once (1 = single) */
  max?: number;
  /** video length cap in seconds (defaults to the chat limit) */
  maxVideoSec?: number;
  /** native crop at pick time (single photo only), e.g. [1, 1] for avatars */
  aspect?: [number, number];
  /** Hush "Original quality" (features.chatMultiSend): no re-compression from us */
  original?: boolean;
};

export const MAX_VIDEO_SEC = 60;
const IMG_EXT = ['jpg', 'jpeg', 'png', 'webp', 'gif']; const VID_EXT = ['mp4', 'mov', 'webm'];

/** The phone's picker tells milliseconds, the browser's tells seconds: read as milliseconds, a 6 second video was cut to 0.006. */
export const pickedSec = (d: number, os: string) => (os === 'web' ? d : d / 1000);

function toPicked(a: ImagePicker.ImagePickerAsset, maxVid: number, maxBytes: number): PickedMedia {
  const isVideo = a.type === 'video' || (a.mimeType ?? '').startsWith('video/');
  const durationSec = isVideo && a.duration ? pickedSec(a.duration, Platform.OS) : undefined;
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
  const maxVid = o.maxVideoSec ?? limit('chatVideoMaxSec', MAX_VIDEO_SEC); const maxBytes = (() => { const m = currentUploadMax(); return limit('uploadMaxBytes', 0) > 0 ? m : Math.min(m, limit('fileMaxMB', m / 1048576) * 1048576); })();
  // One camera in every place (features.snapFirst, OFF): ours, over the whole screen. It asks for the camera itself and is closed like the phone's: nothing comes back.
  if (source === 'camera' && ownShot({ on: snapOn(useConfig.getState().cfg.features), host: useShot.getState().host, crop: !!o.aspect })) {
    const s = await askShot({ allow, front: o.front, maxSec: maxVid }); if (!s) return [];
    let size = 0; try { if (Platform.OS !== 'web') size = new File(s.uri).size ?? 0; } catch { /* the size stays unknown; the server still checks it */ }
    return [toPicked({ uri: s.uri, type: s.kind, mimeType: s.kind === 'video' ? 'video/mp4' : /^data:image\/png/.test(s.uri) ? 'image/png' : 'image/jpeg', fileName: s.kind === 'video' ? 'video.mp4' : 'photo.jpg', fileSize: size, width: s.width ?? 0, height: s.height ?? 0, duration: s.durationSec ? (Platform.OS === 'web' ? s.durationSec : s.durationSec * 1000) : undefined } as ImagePicker.ImagePickerAsset, maxVid, maxBytes)];
  }
  if (source === 'camera') { let p = await ImagePicker.getCameraPermissionsAsync(); if (!p.granted) { opening(); p = await ImagePicker.requestCameraPermissionsAsync(); } if (!p.granted) { if (!p.canAskAgain) await offInSettings('camera'); return []; } }   // the gallery needs no permission: the phone's own picker gives only what is picked
  if (source === 'gallery') { const given = takeHeld().filter(f => allow === 'all' || allow === `${f.kind}s`).slice(0, max); if (given.length) return given.map(f => ({ ...toPicked({ uri: f.uri, fileName: f.name, mimeType: f.mime, fileSize: f.size, type: f.kind, width: f.w ?? 0, height: f.h ?? 0 }, maxVid, maxBytes), ...(f.clear ? { clear: true } : {}) })); }      // dropped or pasted on a computer: the same limits as picked ones
  const crop = !!o.aspect && max === 1 && allow === 'images';
  const one = !o.original && askEachOn(useConfig.getState().cfg.features) ? await askQuality() : undefined; if (one === null) return [];   // chosen for this upload only
  const opts: ImagePicker.ImagePickerOptions = { mediaTypes, quality: 0.85, ...(o.original ? originalQuality() : pickerQuality(one)), preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible, videoMaxDuration: maxVid, allowsMultipleSelection: max > 1, selectionLimit: max > 1 ? max : undefined, orderedSelection: max > 1, allowsEditing: crop, aspect: crop ? o.aspect : undefined };   // an iPhone keeps photos as HEIC, which nobody else can open: it hands over a JPEG
  const tool: Shrinker | null = Platform.OS === 'android' && (useConfig.getState().cfg.features as any)?.photoShrink === true && (opts.quality ?? 1) < 1 ? requireOptionalNativeModule('VlPhoto') : null; const q = opts.quality ?? 1; if (tool) opts.quality = 1;   // 1 = the picker only copies the file
  const films = source === 'gallery' && allow !== 'videos' && Platform.OS !== 'web' && (useConfig.getState().cfg.features as any)?.movingPhotos === true;   // the phone keeps the film behind the photo: only an untouched copy still has it
  if (films) { if (Platform.OS === 'ios') opts.mediaTypes = [...mediaTypes, 'livePhotos']; else opts.quality = 1; }
  opening(); const r = source === 'camera' ? await ImagePicker.launchCameraAsync(o.front ? { ...opts, cameraType: ImagePicker.CameraType.front } : opts) : await ImagePicker.launchImageLibraryAsync(opts);
  if (r.canceled || !r.assets?.length) return [];
  const got = r.assets.slice(0, max); const film = films && got.length === 1 && !crop ? await filmOf(got[0]) : undefined;
  const ready = tool ? await smaller(got, tool, q, $t('app.lib.media.photo_not_opened', 'This photo is too big or damaged, so it can’t be opened on this phone. Try a smaller one.'), u => { try { new File(u).delete(); } catch {} }) : got;
  const vtool: VideoShrinker | null = Platform.OS === 'android' && !o.original && (useConfig.getState().cfg.features as any)?.videoShrink === true ? requireOptionalNativeModule('VlVideo') : null;   // M09, OFF; no part in the build = as picked
  const sent = vtool ? await smallerVideos(ready, vtool, u => { try { new File(u).delete(); } catch {} }) : ready;
  try { return sent.map(a => ({ ...toPicked(a, maxVid, maxBytes), ...(film ? { film } : {}) })); }
  catch (e) { if (Platform.OS !== 'web') for (const u of [...sent.map(a => a.uri), film]) if (u?.includes('/ImagePicker/')) try { new File(u).delete(); } catch { /* gone */ } throw e; }      // refused (too big, too long): nobody gets the copies, so they don't stay
}

/** The film of one picked photo as a file of its own, or undefined: an iPhone hands it over, an Android phone keeps it at the end of the photo. */
async function filmOf(a: ImagePicker.ImagePickerAsset): Promise<string | undefined> {
  if (a.type === 'video') return undefined;
  if (a.pairedVideoAsset?.uri) return a.pairedVideoAsset.uri;
  if (Platform.OS !== 'android' || (a.fileSize ?? 0) > 40_000_000) return undefined;
  try { const b = await new File(a.uri).bytes(); const at = filmAt(b); if (at < 0) return undefined;
    const f = new File(Paths.cache, `moving-${Date.now()}.mp4`); f.create(); f.write(b.slice(at)); return f.uri;
  } catch { return undefined; }      // the photo still goes, without its film
}

/** Uploads a picked photo or video; a photo whose film was chosen goes as a moving photo. */
export async function uploadPicked(f: PickedMedia, onProgress?: (p: number) => void): Promise<{ url: string; kind?: string; mime?: string }> {
  const ph = await uploadMedia(f.uri, f.mime, f.name, onProgress); if (!f.film || !f.moving) return ph;
  const mov = /\.mov$/i.test(f.film); const fi = await uploadMedia(f.film, mov ? 'video/quicktime' : 'video/mp4', mov ? 'film.mov' : 'film.mp4');
  return call('POST', '/media/moving', { photo: ph.url, film: fi.url, sound: f.moving === 'sound' });
}

/** Single pick (kept for existing callers). Null when cancelled. */
export async function pickMedia(source: 'gallery' | 'camera', allow: 'all' | 'images' | 'videos' = 'all', o: Omit<PickOpts, 'allow' | 'max'> = {}): Promise<PickedMedia | null> {
  return (await pickMany(source, { ...o, allow, max: 1 }))[0] ?? null;
}

// ---------- Darkroom edits (non-destructive; the original upload is never changed) ----------
export type Aspect = 'orig' | '1:1' | '4:5' | '16:9' | '9:16';
export const ASPECTS: { key: Aspect; label: string; ar?: number }[] = [
  { key: 'orig', label: 'Original' }, { key: '1:1', label: 'Square', ar: 1 }, { key: '4:5', label: 'Portrait', ar: 4 / 5 },
  { key: '16:9', label: 'Wide', ar: 16 / 9 }, { key: '9:16', label: 'Story / Flick 9:16', ar: 9 / 16 }  /* a Story and a Flick cover are the same vertical shape */];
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

/** Selected media before publish: add / remove / replace / move, then uploadAll() with per-item progress and retry. */
export function useMediaTray(max = 10) {
  const [snap, setSnap] = useState<TraySnapshot>({ items: [], locked: false }); const maxRef = useRef(max); maxRef.current = max;
  const ref = useRef<ReturnType<typeof makeTray> | null>(null);
  if (!ref.current) ref.current = makeTray({ upload: uploadPicked, changed: setSnap, max: () => maxRef.current, noEdit: NO_EDIT });
  const t = ref.current; const { items, locked } = snap;
  /** Per-item edits for the API (null where unedited); null when nothing is edited at all. */
  const apiEdits = (): (ApiEdit | null)[] | null => { const l = t.items.map(x => toApiEdit(x.edit, x.file.width, x.file.height)); return l.some(Boolean) ? l : null; };
  const progress = items.length ? items.reduce((a, x) => a + (x.status === 'done' ? 1 : x.progress), 0) / items.length : 0;
  return { items, locked, hold: t.hold, isLocked: () => t.locked, add: t.add, addRemote: t.addRemote, remove: t.remove, replace: t.replace, swapRemote: t.swapRemote, swapDone: t.swapDone, appendRemote: t.appendRemote, current: () => t.items, move: t.move, clear: t.clear, setEdit: t.setEdit, editAll: t.editAll,
    apiEdits, uploadAll: t.uploadAll, retry: t.retry, progress, full: items.length >= max, max };
}
