// 41 decisions #16 (vl5 audit #46): an encrypted chat in a browser needs a place to keep its key that no script and no copy of the disk can
// read out: an AES key marked non-extractable, kept in IndexedDB, on a secure (https) page. Where a browser can't do that (an http page, a
// private window that blocks storage, an old browser), the chat says "open it in the app" instead of pretending. features.webSealOpenApp, OFF.
// Pure but for `useWebKeys` (test/webKeys.test.ts).
import type { Keep } from './sealed/keep';

/** Asked for real, not guessed from names: makes a locked key, stores it, reads it back, uses it, and cleans up. Never throws. */
export async function canKeepKeys(d: Keep, lasting: boolean, c: Crypto | undefined = globalThis.crypto): Promise<boolean> {
  if (!lasting || !c?.subtle) return false;
  const name = `probe-${c.getRandomValues(new Uint32Array(2)).join('')}`;
  try {
    const k = await c.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']); await d.set(name, k);
    const back = (await d.get(name)) as CryptoKey | undefined; if (!back || back.extractable) return false;
    const iv = c.getRandomValues(new Uint8Array(12)); const ct = await c.subtle.encrypt({ name: 'AES-GCM', iv }, k, new Uint8Array([7]));
    return new Uint8Array(await c.subtle.decrypt({ name: 'AES-GCM', iv }, back, ct))[0] === 7;
  } catch { return false; } finally { try { await d.remove(name); } catch {} }
}
/** Only on the web, only with the switch, only in an encrypted chat, and only after the browser failed the check. */
export const openInApp = (x: { web: boolean; on: boolean; sealed: boolean; keeps: boolean | null }) => x.web && x.on && x.sealed && x.keeps === false;
