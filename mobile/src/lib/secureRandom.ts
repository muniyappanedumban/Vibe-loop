/** The app's secure random numbers. A phone's JavaScript engine (Hermes) has none, and tweetnacl then throws "no PRNG": no encryption key, no vault, no backup could ever be
 *  made on a phone. The phone's own source is reached through the uuidv4 that Expo's core brings (Android: java.util.UUID on SecureRandom, iOS: UUID()). Several fresh ones
 *  are hashed together, so every 32 bytes given out rest on 4 × 122 random bits. Never Math.random, never the clock: without a source it stays an error. 
 *  What it rests on is platform documentation; no test or emulator can prove it: Android's java.util.UUID.randomUUID() is documented to use a
 *  "cryptographically strong pseudo random number generator" (developer.android.com/reference/java/util/UUID). What Apple promises for UUID()
 *  could not be read (30 Nov 2026), so the iOS half waits for the outside reader. */
type Nacl = { randomBytes(n: number): Uint8Array; hash(m: Uint8Array): Uint8Array; setPRNG(f: (x: Uint8Array, n: number) => void): void };
const V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
export function source(hash: Nacl['hash'], uuid: () => string): (n: number) => Uint8Array {
  let last = ''; let count = 0;
  const one = (): string => { const u = uuid(); if (typeof u !== 'string' || !V4.test(u) || u === last) throw new Error('no secure random source'); last = u; return u.toLowerCase().replace(/-/g, ''); };
  const block = (): Uint8Array => { const s = one() + one() + one() + one() + (++count).toString(16).padStart(8, '0'); const m = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) m[i] = s.charCodeAt(i); return hash(m).subarray(0, 32); };
  return n => { const out = new Uint8Array(n); for (let i = 0; i < n; i += 32) out.set(block().subarray(0, Math.min(32, n - i)), i); return out; };
}
/** 'own': the engine has one (a browser, node). 'phone': the phone's is used from now on. 'none': there is none, and everything that needs one goes on failing. */
export function installRandom(nacl: Nacl, uuid: (() => string) | undefined): 'own' | 'phone' | 'none' {
  try { if (nacl.randomBytes(8).length === 8) return 'own'; } catch { /* below */ }
  if (typeof uuid !== 'function') return 'none';
  const get = source(nacl.hash, uuid); try { const a = get(32), b = get(32); if (a.every((x, i) => x === b[i])) return 'none'; } catch { return 'none'; }
  nacl.setPRNG((x, n) => { const r = get(n); for (let i = 0; i < n; i++) x[i] = r[i]; r.fill(0); });
  return 'phone';
}
