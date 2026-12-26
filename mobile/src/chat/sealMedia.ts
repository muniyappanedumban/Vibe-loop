// Photos and videos encrypted on the phone (features.e2eeMedia, OFF): reading, uploading and opening. Pure parts: sealMediaCore.ts.
import nacl from 'tweetnacl';
import { encodeBase64, decodeBase64 } from 'tweetnacl-util';
import { Platform } from 'react-native';
import { useSession } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import type { PickedMedia } from '../lib/media';
/** What can be sealed: a photo, a video, a voice note or a paper. */
export type ToSeal = Omit<PickedMedia, 'kind'> & { kind: PickedMedia['kind'] | 'voice' | 'paper'; wave?: string };
import { cleanMeta, maySeal, seal, unseal, type SealedFile } from './sealMediaCore';

async function read(uri: string): Promise<Uint8Array> {
  if (Platform.OS === 'web') return new Uint8Array(await (await fetch(uri)).arrayBuffer());
  const { File } = require('expo-file-system'); return await new File(uri).bytes();
}
async function keep(bytes: Uint8Array, name: string, mime: string): Promise<string> {
  if (Platform.OS === 'web') return URL.createObjectURL(new Blob([bytes as BlobPart], { type: mime }));
  const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `${Date.now().toString(36)}-${name.replace(/[^\w.-]/g, '_')}`);
  f.create({ overwrite: true }); await f.write(bytes); return f.uri;
}

/** Cleaned, sealed with a key of its own, uploaded. The key is returned for the encrypted message and never sent anywhere else. */
export async function sealAndUpload(m: ToSeal, onProgress?: (p: number) => void): Promise<SealedFile> {
  if (!maySeal(m.mime)) throw new Error('This kind of file can’t be sent encrypted yet. Choose a JPEG or PNG photo, an MP4 or MOV video, or a PDF, Word, Excel, PowerPoint or text file.');
  const key = nacl.randomBytes(nacl.secretbox.keyLength);
  const sealed = seal(cleanMeta(await read(m.uri), m.mime), key);
  const base = m.name.replace(/\.[^.]*$/, '').slice(0, 60) || 'media';
  const tmp = await keep(sealed, `${base}.vlenc`, 'application/octet-stream');
  try { const r = await uploadMedia(tmp, 'application/octet-stream', `${base}.vlenc`, onProgress);
    return { url: r.url, key: encodeBase64(key), mime: m.mime, name: m.name, size: sealed.length, w: m.width, h: m.height, dur: m.durationSec, ...(m.wave ? { wave: m.wave } : {}) };
  } finally { if (Platform.OS === 'web') URL.revokeObjectURL(tmp); else try { const { File } = require('expo-file-system'); new File(tmp).delete(); } catch {} }
}

const opened = new Map<string, Promise<string | null>>();      // this session only; an account switch empties it
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) opened.clear(); });
/** A local address of the opened file, or null when it can't be opened (changed, gone, or not for this phone). */
export function openSealed(f: SealedFile): Promise<string | null> {
  let p = opened.get(f.url);
  if (!p) {
    p = (async () => {
      const s = useSession.getState(); const r = await fetch(s.apiUrl + f.url, { headers: s.token ? { authorization: `Bearer ${s.token}` } : {} });
      if (!r.ok) return null;
      const out = unseal(new Uint8Array(await r.arrayBuffer()), decodeBase64(f.key)); return out ? keep(out, f.name, f.mime) : null;
    })().catch(() => null);
    opened.set(f.url, p); p.then(v => { if (!v) opened.delete(f.url); });
  }
  return p;
}

/** A sealed view-once was closed: the opened copies on this phone go (the server's copy went with the ack). */
export function forgetOpened(files: SealedFile[]) {
  for (const f of files) {
    const p = opened.get(f.url); opened.delete(f.url);
    p?.then(uri => { if (!uri) return; if (Platform.OS === 'web') URL.revokeObjectURL(uri); else try { const { File } = require('expo-file-system'); new File(uri).delete(); } catch {} });
  }
}

/** Reporting an encrypted photo/video: the reporter's phone opens it and sends that one copy to safety staff, as an ordinary private upload
 *  (so the server's own cleaning, blocklist and scanning see it). Nothing else of the chat goes with it. */
export async function evidenceOf(files: SealedFile[]): Promise<string[]> {
  const out: string[] = [];
  for (const f of files) { const uri = await openSealed(f); if (uri) out.push((await uploadMedia(uri, f.mime, f.name)).url); }
  return out;
}
