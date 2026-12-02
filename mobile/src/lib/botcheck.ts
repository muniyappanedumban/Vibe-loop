// Sign-up bot check (server lane #257, admin setting security.signupBotCheck, off by default).
// GET /auth/challenge → {required, id, salt, bits, exp, sig}; when required, find an integer nonce so that
// sha256(salt + ":" + nonce) has at least `bits` leading zero bits, and send it as `bot` with the sign-up.
// Pure-JS SHA-256 (no native module); yields to the UI every few thousand tries.
import { call } from './api';

const K = new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
const W = new Uint32Array(64);

/** SHA-256 of an ASCII string; returns the 8 state words. */
export function sha256Words(s: string): Uint32Array {
  const n = s.length, blocks = ((n + 9 + 63) >> 6), bytes = new Uint8Array(blocks * 64);
  for (let i = 0; i < n; i++) bytes[i] = s.charCodeAt(i) & 0xff;
  bytes[n] = 0x80; const bitLen = n * 8; const e = bytes.length;
  bytes[e - 4] = (bitLen >>> 24) & 0xff; bytes[e - 3] = (bitLen >>> 16) & 0xff; bytes[e - 2] = (bitLen >>> 8) & 0xff; bytes[e - 1] = bitLen & 0xff;
  const H = new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
  for (let b = 0; b < blocks; b++) {
    for (let i = 0; i < 16; i++) { const o = b * 64 + i * 4; W[i] = (bytes[o] << 24) | (bytes[o + 1] << 16) | (bytes[o + 2] << 8) | bytes[o + 3]; }
    for (let i = 16; i < 64; i++) {
      const x = W[i - 15], y = W[i - 2];
      const s0 = ((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3);
      const s1 = ((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10);
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0;
    }
    let a = H[0], bb = H[1], c = H[2], d = H[3], ee = H[4], f = H[5], g = H[6], h = H[7];
    for (let i = 0; i < 64; i++) {
      const S1 = ((ee >>> 6) | (ee << 26)) ^ ((ee >>> 11) | (ee << 21)) ^ ((ee >>> 25) | (ee << 7));
      const t1 = (h + S1 + ((ee & f) ^ (~ee & g)) + K[i] + W[i]) | 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const t2 = (S0 + ((a & bb) ^ (a & c) ^ (bb & c))) | 0;
      h = g; g = f; f = ee; ee = (d + t1) | 0; d = c; c = bb; bb = a; a = (t1 + t2) | 0;
    }
    H[0] += a; H[1] += bb; H[2] += c; H[3] += d; H[4] += ee; H[5] += f; H[6] += g; H[7] += h;
  }
  return H;
}

export const leadingZeroBits = (h: Uint32Array) => { let z = 0; for (const w of h) { if (w === 0) { z += 32; continue; } return z + Math.clz32(w); } return z; };

export async function solve(salt: string, bits: number, maxMs = 60_000): Promise<number> {
  const t0 = Date.now(); const prefix = salt + ':';
  for (let n = 0; ; n++) {
    if (leadingZeroBits(sha256Words(prefix + n)) >= bits) return n;
    if (n % 4000 === 3999) { await new Promise(r => setTimeout(r, 0)); if (Date.now() - t0 > maxMs) throw new Error("Couldn't verify this sign-up — try again"); }
  }
}

type Challenge = { required: boolean; id?: string; salt?: string; bits?: number; exp?: number; sig?: string };
/** Extra body fields for /auth/register and /auth/signup. Empty when the server doesn't ask (or is older). */
export async function botFields(): Promise<Record<string, unknown>> {
  let ch: Challenge;
  try { ch = await call<Challenge>('GET', '/auth/challenge'); } catch (e: any) { if (e?.status === 404) return {}; throw e; }
  if (!ch?.required || !ch.salt || !ch.bits) return { website: '' };
  const nonce = await solve(ch.salt, ch.bits);
  return { website: '', bot: { id: ch.id, salt: ch.salt, bits: ch.bits, exp: ch.exp, sig: ch.sig, nonce: String(nonce) } };
}
