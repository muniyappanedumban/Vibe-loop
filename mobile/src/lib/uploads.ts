// Resumable chunked uploads (admin maximum: limits.uploadMaxBytes > uploadMaxMB > 1 GB; R96) to POST /uploads → PUT chunk → complete. Survives app restarts via the outbox.
import { isMine, noteMine, usedIn } from './mineMark';
import { Platform } from 'react-native';
import { call, useSession, ApiError, refreshAccess } from './api';
import { within, putOnce } from './retryPolicy';
import { realFile } from './fileKind';
import { keepSent, showUrl } from './showUrl';
import { uploadLoop, UploadError, uploadMax, DEFAULT_MAX_UPLOAD } from './uploadLoop';
import { useConfig } from './config';
import { pieceNow } from './lowSignal';
import { sha256Hex } from './sha256Bytes';

export type UploadFile = { uri: string; name: string; mime: string; size: number };
export type UploadState = { uploadId?: string; received?: number };
const PUT_MS = 180_000, COMPLETE_MS = 300_000;   // complete hashes, scans and strips the whole file on the server
const CHUNK = 5 * 1024 * 1024;
export const MAX_UPLOAD = DEFAULT_MAX_UPLOAD;   // fallback only; the live maximum is uploadMax(cfg.limits) (R96)
export const currentUploadMax = () => uploadMax(useConfig.getState().cfg.limits as any);
// R96: hex SHA-256 of every chunk (WebCrypto where present, else pure JS). Required by the server for files over 4 GB.
async function chunkSha(body: unknown): Promise<string | undefined> {
  const buf = body instanceof Uint8Array ? body : body && typeof (body as any).arrayBuffer === 'function' ? new Uint8Array(await (body as Blob).arrayBuffer()) : null; if (!buf) return undefined;
  const sub = (globalThis as any).crypto?.subtle;
  if (sub) { const h = new Uint8Array(await sub.digest('SHA-256', buf)); return Array.from(h, b => b.toString(16).padStart(2, '0')).join(''); }
  return sha256Hex(buf);   // native without WebCrypto: pure JS (the server requires it on every chunk above 4 GB)
}

// Web: the picked file's Blob is fetched once per uri and sliced per chunk (re-fetching it for every 5 MB chunk of a 1 GB file exhausts memory).
const webBlobs = new Map<string, Promise<Blob>>();
const webBlob = (uri: string) => { let b = webBlobs.get(uri); if (!b) { b = fetch(uri).then(r => r.blob()); b.catch(() => webBlobs.delete(uri)); webBlobs.set(uri, b); } return b; };

async function readChunk(f: UploadFile, offset: number, len: number): Promise<Blob | Uint8Array> {
  if (Platform.OS === 'web') return (await webBlob(f.uri)).slice(offset, offset + len);
  const { File, FileMode } = process.env.EXPO_OS === 'web' ? {} as any : require('expo-file-system');
  const h = new File(f.uri).open(FileMode.ReadOnly);
  try { h.offset = offset; return await h.readBytes(len); } finally { h.close(); }
}

export async function fileSize(uri: string): Promise<number> {
  if (Platform.OS === 'web') return (await webBlob(uri)).size;
  const { File } = process.env.EXPO_OS === 'web' ? {} as any : require('expo-file-system'); return new File(uri).size ?? 0;
}

/** Uploads (or resumes) a file. Calls onState after each chunk so the outbox can persist progress. */
/** Thrown between chunks when the person paused this upload (curated #007); progress is kept on the server. */
export class UploadPaused extends Error { constructor() { super('Paused'); } }
export async function uploadResumable(f: UploadFile, st: UploadState, onState: (s: UploadState) => void, onProgress?: (p: number) => void, paused?: () => boolean) {
  try { const r = await uploadOnce(f, st, onState, onProgress, paused); if (r?.url && isMine(f.uri)) { noteMine(r.url); await call('POST', '/me/avatar/picture', { url: String(r.url).split('?')[0] }).catch(() => {}); } return r; } finally { webBlobs.delete(f.uri); }  // free the cached Blob once this upload settles
}
async function uploadOnce(f: UploadFile, st: UploadState, onState: (s: UploadState) => void, onProgress?: (p: number) => void, paused?: () => boolean): Promise<any> {
  const size = await fileSize(f.uri).catch(() => 0);
  const account = useSession.getState().activeId;
  const mine = () => { if (useSession.getState().activeId !== account) throw new UploadError(0, 'Waiting for this account'); };   // never send A's file with B's session
  try {
    return await uploadLoop({
      size: async () => size,
      read: async (offset, len) => { const body = await readChunk(f, offset, len); return { body, bytes: body instanceof Uint8Array ? body.byteLength : body.size }; },
      create: async n => {
        const h = await readChunk(f, 0, Math.min(64, n)); const head = h instanceof Uint8Array ? h : new Uint8Array(await h.arrayBuffer());
        const real = realFile(f.name, head); if ('error' in real) throw new UploadError(415, real.error);
        mine(); return call<any>('POST', '/uploads', { filename: real.name, size: n, mime: real.mime, ...(usedIn(f.uri).length ? { usedIds: usedIn(f.uri) } : {}) }, 30_000).catch((e: any) => {
          if (e?.status === 507) throw new UploadError(503, 'The server is short of space right now — the upload will try again later');   // R96: retry later
          if (e?.status === 429 && n > 4_000_000_000) throw new UploadError(429, e?.message || 'You already have 2 unfinished uploads over 4 GB — finish or remove one first', e?.retryAfter);
          throw e; });
      },
      status: id => (mine(), call<any>('GET', `/uploads/${id}`)),
      hash: chunkSha,
      put: async (id, offset, body, sha256) => {
        if (paused?.()) throw new UploadPaused();   // curated #007: stop between chunks; the server keeps what it has
        const send = () => within(PUT_MS, async signal => { mine();
        const { apiUrl, token } = useSession.getState(); let r: Response;
        try { r = await fetch(`${apiUrl}/uploads/${id}/chunk?offset=${offset}`, { method: 'PUT', headers: { authorization: `Bearer ${token}`, 'content-type': 'application/octet-stream', ...(sha256 ? { 'x-chunk-sha256': sha256 } : {}) }, signal, body: body as any }); }
        catch { throw new UploadError(0, 'Offline — upload will resume automatically'); }
        const j = await r.json().catch(() => ({})); const ra = parseInt(r.headers.get('retry-after') ?? '', 10);
        return { status: r.status, received: j.received as number | undefined, detail: typeof j.detail === 'string' ? j.detail : undefined, retryAfter: isFinite(ra) ? ra : undefined };
        }, () => new UploadError(408, 'The network is too slow right now — trying again'));
        return putOnce(send, refreshAccess);
      },
      complete: id => (mine(), call<any>('POST', `/uploads/${id}/complete`, undefined, COMPLETE_MS)),
    }, st, onState, { chunk: pieceNow(useConfig.getState().cfg, CHUNK), max: currentUploadMax(), onProgress, beforeChunk: () => { if (paused?.()) throw new UploadPaused(); } });
  } catch (e) { throw e instanceof UploadError ? new ApiError(e.status, e.message, e.retryAfter) : e; }
}

/** One-shot helper for Glow (Drops, Blinks, avatar/cover): resumable upload of a picked photo/video → { url, kind }. */
export async function uploadMedia(uri: string, mime: string, name: string, onProgress?: (p: number) => void): Promise<{ url: string; kind: string; mime: string; durationSec?: number }> {
  const size = await fileSize(uri);
  const { okToUploadNow } = require('./netWarn');
  if (!(await okToUploadNow(size, 'glow'))) throw new ApiError(0, 'Upload cancelled — send it on Wi-Fi');
  const r = await uploadResumable({ uri, name, mime, size }, {}, () => {}, onProgress); if (r?.url && mime.startsWith('image/')) keepSent(r.url, uri); return r;
}
export const isVideoUrl = (u?: string | null) => !!u && /\.(mp4|mov|webm|m4v)(\?|$)/i.test(u);
/** EM-13-062 audio Blinks: voice clips are stored as m4a / aac / mp3 / ogg / wav uploads. */
export const isAudioUrl = (u?: string | null) => !!u && /\.(m4a|aac|mp3|ogg|oga|wav|weba)(\?|$)/i.test(u);

/** The cover of a post's video, or of one of its files (null until the server has made it). The cover of a private video opens only by this viewer's link (showUrl), as the video does. */
export const posterOf = (p: { media?: { poster?: string }[] | null; edit?: any }, i = 0): string | null => showUrl(p.media?.[i]?.poster ?? (i ? null : p.edit?.poster));
/** The picture of a post, a story or a highlight in a list: the photo itself, or the cover of a video. A video file is no picture: a list that was given one stayed dark. null = no cover yet, the coloured ground shows. */
export const pictureOf = (p: { mediaUrl?: string | null; mediaKind?: string | null; kind?: string | null; media?: any; edit?: any }): string | null => (p.mediaKind === 'video' || p.kind === 'motion' || isVideoUrl(p.mediaUrl) ? posterOf(p) : showUrl(p.mediaUrl));
