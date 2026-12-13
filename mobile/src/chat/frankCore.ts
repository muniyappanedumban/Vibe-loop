// L1531 message franking (features.messageFranking, OFF): the pure part, no React Native. See backend/app/franking.py for the scheme.
// The franking key and the text go INSIDE the sealed box; only the commitment fc = HMAC-SHA512(fk, text) is in the clear.
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';   // default import: works in the app and in node tests (CommonJS)
const { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } = naclUtil;

const BLOCK = 128;   // SHA-512 block size
/** HMAC-SHA512 (RFC 2104) on tweetnacl's SHA-512. */
export function hmacSha512(key: Uint8Array, msg: Uint8Array): Uint8Array {
  let k = key.length > BLOCK ? nacl.hash(key) : key;
  const pad = new Uint8Array(BLOCK); pad.set(k);
  const inner = new Uint8Array(BLOCK + msg.length), outer = new Uint8Array(BLOCK + 64);
  for (let i = 0; i < BLOCK; i++) { inner[i] = pad[i] ^ 0x36; outer[i] = pad[i] ^ 0x5c; }
  inner.set(msg, BLOCK); outer.set(nacl.hash(inner), BLOCK);
  return nacl.hash(outer);
}
export const commitment = (fk: Uint8Array, text: string) => encodeBase64(hmacSha512(fk, decodeUTF8(text)));

/** Sending: the plaintext that is sealed, and the commitment sent beside it. */
export function frank(text: string): { sealed: string; fc: string } {
  const fk = nacl.randomBytes(32);
  return { sealed: JSON.stringify({ vlf: 1, t: text, fk: encodeBase64(fk) }), fc: commitment(fk, text) };
}

const eq = (a: string, b: string) => { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
/** Receiving: with no fc the plaintext is as sent (an older or unfranked message). With fc it must be our wrapper AND match fc,
 *  or the message is refused (null): a sender can't show one text and have another proven. */
export function unfrank(plain: string, fc?: string): { text: string; fk: string | null } | null {
  if (!fc) return { text: plain, fk: null };
  try {
    const w = JSON.parse(plain);
    if (w?.vlf !== 1 || typeof w.t !== 'string' || typeof w.fk !== 'string') return null;
    const fk = decodeBase64(w.fk); if (fk.length !== 32) return null;
    return eq(commitment(fk, w.t), fc) ? { text: w.t, fk: w.fk } : null;
  } catch { return null; }
}
