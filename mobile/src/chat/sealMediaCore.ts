// Photos and videos encrypted on the phone (features.e2eeMedia, OFF): the pure parts, tested in test/sealMedia.test.ts.
// The file is cleaned (no place or camera details), sealed with its own random key (NaCl secretbox), and the server keeps only
// MAGIC + nonce + sealed bytes. Its key travels inside the end-to-end encrypted message (e2ee.ts), so only the chat's phones can open it.
import nacl from 'tweetnacl';

export const MAGIC = new TextEncoder().encode('VLENC1\n');      // routes_uploads.SEALED_MAGIC
export type SealedFile = { url: string; key: string; mime: string; name: string; size: number; w?: number; h?: number; dur?: number; /** how a voice note sounds (lib/voiceWave.ts); read with readWave only */ wave?: string };
export type SealedMedia = { vlm: 1; text: string; files: SealedFile[] };
const TAG = '\u0001vlm:';

export const SEALABLE = ['image/jpeg', 'image/png', 'video/mp4', 'video/quicktime'];
/** Voice notes and papers of the usual kinds (26 Dec 2026). No web page, program or packed file: those are never opened from an encrypted message. */
export const SEALABLE_NOTES = ['audio/m4a', 'audio/mp4', 'audio/x-m4a', 'audio/aac', 'audio/mpeg'];
export const SEALABLE_PAPERS = ['application/pdf', 'text/plain', 'application/msword', 'application/vnd.ms-excel', 'application/vnd.ms-powerpoint',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'application/vnd.openxmlformats-officedocument.presentationml.presentation'];
export const maySeal = (mime: string) => SEALABLE.includes(mime) || SEALABLE_NOTES.includes(mime) || SEALABLE_PAPERS.includes(mime);
export const packMedia = (text: string, files: SealedFile[]): string => TAG + JSON.stringify({ vlm: 1, text, files } satisfies SealedMedia);
/** null: an ordinary message. A broken or foreign payload is null too: never half shown. */
export function parseMedia(plain?: string | null): SealedMedia | null {
  if (!plain || !plain.startsWith(TAG)) return null;
  try {
    const j = JSON.parse(plain.slice(TAG.length));
    if (j?.vlm !== 1 || typeof j.text !== 'string' || !Array.isArray(j.files) || !j.files.length || j.files.length > 10) return null;
    const ok = j.files.every((f: any) => typeof f?.url === 'string' && /^\/media\/[\w-]+\.vlenc$/.test(f.url) && typeof f.key === 'string' && f.key.length === 44
      && typeof f.mime === 'string' && (/^(image|video)\//.test(f.mime) || SEALABLE_NOTES.includes(f.mime) || SEALABLE_PAPERS.includes(f.mime)) && typeof f.name === 'string');
    return ok ? j as SealedMedia : null;
  } catch { return null; }
}

/** Seal: MAGIC | 24-byte nonce | secretbox. */
export function seal(bytes: Uint8Array, key: Uint8Array): Uint8Array {
  const nonce = nacl.randomBytes(nacl.secretbox.nonceLength); const box = nacl.secretbox(bytes, nonce, key);
  const out = new Uint8Array(MAGIC.length + nonce.length + box.length); out.set(MAGIC); out.set(nonce, MAGIC.length); out.set(box, MAGIC.length + nonce.length); return out;
}
/** null: not ours, or changed on the way (the MAC fails). */
export function unseal(data: Uint8Array, key: Uint8Array): Uint8Array | null {
  if (data.length < MAGIC.length + 24 + 16 || MAGIC.some((b, i) => data[i] !== b)) return null;
  const n = MAGIC.length; return nacl.secretbox.open(data.subarray(n + 24), data.subarray(n, n + 24), key);
}

/** How a JPEG's EXIF says it is to be turned (2 to 8; 1 = as it is, or unreadable). */
function exifTurn(x: Uint8Array): number {
  if (x.length < 16 || x[0] !== 0x45 || x[1] !== 0x78 || x[2] !== 0x69 || x[3] !== 0x66) return 1;
  const t = x.subarray(6), le = t[0] === 0x49; const n = (o: number) => (le ? t[o] | (t[o + 1] << 8) : (t[o] << 8) | t[o + 1]);
  const at = le ? n(4) + n(6) * 65536 : n(4) * 65536 + n(6); if (at + 2 > t.length) return 1;
  for (let k = 0, f = at + 2; k < n(at) && f + 12 <= t.length; k++, f += 12) if (n(f) === 0x0112) { const v = n(f + 8); return v >= 1 && v <= 8 ? v : 1; }
  return 1;
}

/** The server can no longer clean an encrypted file, so the phone does it first: JPEG APP1 (EXIF, GPS, XMP; only how to turn the photo is written back) and APP13 (IPTC);
 *  PNG text and eXIf chunks; MP4/MOV place atoms ((c)xyz, loci): their place blanked with zeros (the atom names stay), sizes unchanged.
 *  Only these types may be sealed (SEALABLE): a HEIC or WebP photo would keep its place, so it is refused before sealing. */
export function cleanMeta(b: Uint8Array, mime: string): Uint8Array {
  if (mime === 'image/jpeg' && b[0] === 0xff && b[1] === 0xd8) {
    const parts: Uint8Array[] = [b.subarray(0, 2)]; let i = 2, turn = 1;
    while (i + 4 <= b.length && b[i] === 0xff) {
      const m = b[i + 1]; if (m === 0xda) break;      // start of scan: the picture itself follows
      const len = (b[i + 2] << 8) | b[i + 3]; const end = i + 2 + len; if (len < 2 || end > b.length) return b;
      if (m === 0xe1) turn = turn > 1 ? turn : exifTurn(b.subarray(i + 4, end));
      else if (m !== 0xed) parts.push(b.subarray(i, end)); i = end;
    }
    if (turn > 1) parts.splice(1, 0, new Uint8Array([0xff, 0xe1, 0, 34, 0x45, 0x78, 0x69, 0x66, 0, 0, 0x4d, 0x4d, 0, 42, 0, 0, 0, 8, 0, 1, 0x01, 0x12, 0, 3, 0, 0, 0, 1, 0, turn, 0, 0, 0, 0, 0, 0]));   // only how to turn it: without this a phone's photo arrives on its head
    parts.push(b.subarray(i)); return join(parts);
  }
  if (mime === 'image/png' && b[0] === 0x89 && b[1] === 0x50) {
    const parts: Uint8Array[] = [b.subarray(0, 8)]; let i = 8; const drop = new Set(['tEXt', 'iTXt', 'zTXt', 'eXIf', 'tIME']);
    while (i + 12 <= b.length) {
      const len = ((b[i] << 24) >>> 0) + (b[i + 1] << 16) + (b[i + 2] << 8) + b[i + 3]; const type = String.fromCharCode(...b.subarray(i + 4, i + 8)); const end = i + 12 + len;
      if (end > b.length) return b;
      if (!drop.has(type)) parts.push(b.subarray(i, end)); i = end;
    }
    return join(parts);
  }
  if (mime.startsWith('video/')) {
    const out = b.slice(); const names = [[0xa9, 0x78, 0x79, 0x7a], [0x6c, 0x6f, 0x63, 0x69]];      // (c)xyz, loci
    for (let i = 4; i + 4 <= out.length; i++) {
      if (!names.some(n => out[i] === n[0] && out[i + 1] === n[1] && out[i + 2] === n[2] && out[i + 3] === n[3])) continue;
      const size = ((out[i - 4] << 24) >>> 0) + (out[i - 3] << 16) + (out[i - 2] << 8) + out[i - 1];
      if (size >= 8 && i - 4 + size <= out.length) out.fill(0, i + 4, i - 4 + size);
    }
    return out;
  }
  return b;
}
const join = (p: Uint8Array[]) => { const o = new Uint8Array(p.reduce((n, x) => n + x.length, 0)); let k = 0; for (const x of p) { o.set(x, k); k += x.length; } return o; };
