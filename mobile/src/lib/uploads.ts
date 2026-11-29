// Resumable chunked uploads (up to 1 GB) to POST /uploads → PUT chunk → complete. Survives app restarts via the outbox.
import { Platform } from 'react-native';
import { call, useSession, ApiError } from './api';
import { uploadLoop, UploadError } from './uploadLoop';

export type UploadFile = { uri: string; name: string; mime: string; size: number };
export type UploadState = { uploadId?: string; received?: number };
const CHUNK = 5 * 1024 * 1024;
export const MAX_UPLOAD = 1024 * 1024 * 1024;

// Web: the picked file's Blob is fetched once per uri and sliced per chunk (re-fetching it for every 5 MB chunk of a 1 GB file exhausts memory).
const webBlobs = new Map<string, Promise<Blob>>();
const webBlob = (uri: string) => { let b = webBlobs.get(uri); if (!b) { b = fetch(uri).then(r => r.blob()); b.catch(() => webBlobs.delete(uri)); webBlobs.set(uri, b); } return b; };

async function readChunk(f: UploadFile, offset: number, len: number): Promise<Blob | Uint8Array> {
  if (Platform.OS === 'web') return (await webBlob(f.uri)).slice(offset, offset + len);
  const { File, FileMode } = require('expo-file-system');
  const h = new File(f.uri).open(FileMode.ReadOnly);
  try { h.offset = offset; return await h.readBytes(len); } finally { h.close(); }
}

export async function fileSize(uri: string): Promise<number> {
  if (Platform.OS === 'web') return (await webBlob(uri)).size;
  const { File } = require('expo-file-system'); return new File(uri).size ?? 0;
}

/** Uploads (or resumes) a file. Calls onState after each chunk so the outbox can persist progress. */
export async function uploadResumable(f: UploadFile, st: UploadState, onState: (s: UploadState) => void, onProgress?: (p: number) => void) {
  try { return await uploadOnce(f, st, onState, onProgress); } finally { webBlobs.delete(f.uri); }  // free the cached Blob once this upload settles
}
async function uploadOnce(f: UploadFile, st: UploadState, onState: (s: UploadState) => void, onProgress?: (p: number) => void): Promise<any> {
  const size = await fileSize(f.uri).catch(() => 0);
  try {
    return await uploadLoop({
      size: async () => size,
      read: async (offset, len) => { const body = await readChunk(f, offset, len); return { body, bytes: body instanceof Uint8Array ? body.byteLength : body.size }; },
      create: n => call<any>('POST', '/uploads', { filename: f.name, size: n, mime: f.mime }),
      status: id => call<any>('GET', `/uploads/${id}`),
      put: async (id, offset, body) => {
        const { apiUrl, token } = useSession.getState(); let r: Response;
        try { r = await fetch(`${apiUrl}/uploads/${id}/chunk?offset=${offset}`, { method: 'PUT', headers: { authorization: `Bearer ${token}`, 'content-type': 'application/octet-stream' }, body: body as any }); }
        catch { throw new UploadError(0, 'Offline — upload will resume automatically'); }
        const j = await r.json().catch(() => ({})); return { status: r.status, received: j.received, detail: j.detail };
      },
      complete: id => call<any>('POST', `/uploads/${id}/complete`),
    }, st, onState, { chunk: CHUNK, max: MAX_UPLOAD, onProgress });
  } catch (e) { throw e instanceof UploadError ? new ApiError(e.status, e.message) : e; }
}

/** One-shot helper for Glow (Drops, Blinks, avatar/cover): resumable upload of a picked photo/video → { url, kind }. */
export async function uploadMedia(uri: string, mime: string, name: string, onProgress?: (p: number) => void): Promise<{ url: string; kind: string; mime: string; durationSec?: number }> {
  const size = await fileSize(uri);
  return uploadResumable({ uri, name, mime, size }, {}, () => {}, onProgress);
}
export const isVideoUrl = (u?: string | null) => !!u && /\.(mp4|mov|webm|m4v)(\?|$)/i.test(u);
/** EM-13-062 audio Blinks: voice clips are stored as m4a / aac / mp3 / ogg / wav uploads. */
export const isAudioUrl = (u?: string | null) => !!u && /\.(m4a|aac|mp3|ogg|oga|wav|weba)(\?|$)/i.test(u);

/** Poster frame made by the server's render worker (null until the video Drop is rendered). */
export const posterOf = (p: { media?: { poster?: string }[] | null; edit?: any }): string | null => {
  const u = p.media?.[0]?.poster ?? p.edit?.poster; if (!u) return null;
  const { useSession } = require('./api'); return u.startsWith('/') ? useSession.getState().apiUrl + u : u;
};
