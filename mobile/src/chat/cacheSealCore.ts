// L1512: the pure part of the sealed chat cache (tweetnacl only), so plain node tests can check it. The keychain side is cacheSeal.ts.
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';      // a CommonJS package: the default import works for the app bundler and for node tests alike
const { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } = naclUtil;

export const PREFIX = 'vlseal:1:';
export const newKey = (): Uint8Array => nacl.randomBytes(nacl.secretbox.keyLength);

export function sealWith(k: Uint8Array, json: string): string {
  const nonce = nacl.randomBytes(nacl.secretbox.nonceLength);
  return PREFIX + encodeBase64(nonce) + ':' + encodeBase64(nacl.secretbox(decodeUTF8(json), nonce, k));
}

/** JSON text; an old plain cache as it is; null when sealed and the key is missing or wrong. */
export function openWith(k: Uint8Array | null, raw: string): string | null {
  if (!raw.startsWith(PREFIX)) return raw;
  const [n, box] = raw.slice(PREFIX.length).split(':');
  if (!k || !n || !box) return null;
  try { const out = nacl.secretbox.open(decodeBase64(box), decodeBase64(n), k); return out ? encodeUTF8(out) : null; } catch { return null; }
}
