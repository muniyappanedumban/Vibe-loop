// L1513 (bg vibeloop2): in the browser the E2EE v2 key pair was kept as plain JSON in localStorage, readable by anything that copies that
// storage (a disk copy, a backup, an extension that reads storage). Here it is kept locked by an AES-GCM browser key that is NOT extractable,
// stored in IndexedDB (as sealed/keep.ts does for the Sealed engine): the stored text alone opens nothing. A script running inside the page
// can still use the key while the page is open; that is the limit of any web storage.
// features.webKeyWrap (OFF) decides only whether NEW saves are wrapped; a wrapped value is always read, so turning the switch off never
// strands anybody, and an older plain value is still read as it is (it is wrapped the next time it is saved with the switch on).
// Pure but for `Keep` (test/keyWrap.test.ts with memory()).
import type { Keep } from './sealed/keep';

export const PREFIX = 'vlwrap:1:';
const KEY = 'e2ee-wrap-key';

const b64 = (u: Uint8Array) => { let s = ''; for (const x of u) s += String.fromCharCode(x); return btoa(s); };
const unb64 = (s: string) => Uint8Array.from(atob(s), c => c.charCodeAt(0));

async function wrapKey(d: Keep, make: boolean): Promise<CryptoKey | null> {
  const c = globalThis.crypto;
  if (!c?.subtle) throw new Error('Encrypted chats need a secure (https) page');
  let k = (await d.get(KEY)) as CryptoKey | undefined;
  if (!k && make) { await d.add(KEY, await c.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])); k = (await d.get(KEY)) as CryptoKey; }   // two tabs at once: the first one's stays
  return k ?? null;
}

/** The text to store: wrapped when `on`, else the value as it is. */
export async function wrap(d: Keep, value: string, on: boolean): Promise<string> {
  if (!on) return value;
  const k = await wrapKey(d, true); const iv = globalThis.crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await globalThis.crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k!, new TextEncoder().encode(value)));
  return PREFIX + b64(iv) + ':' + b64(ct);
}

/** The value back: a plain (older) one as it is; a wrapped one opened with the browser key; null when it can't be opened. */
export async function unwrap(d: Keep, stored: string | null): Promise<string | null> {
  if (stored == null || !stored.startsWith(PREFIX)) return stored;
  const [iv, ct] = stored.slice(PREFIX.length).split(':'); const k = await wrapKey(d, false);
  if (!k || !iv || !ct) return null;
  try { return new TextDecoder().decode(await globalThis.crypto.subtle.decrypt({ name: 'AES-GCM', iv: unb64(iv) }, k, unb64(ct))); } catch { return null; }
}
