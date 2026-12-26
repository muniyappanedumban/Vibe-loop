// What a microphone picks up, looked at on the phone and forgotten at once (swaraTutor, soundAlert; both OFF, owner yes 26 Dec 2026).
// Nothing here is kept, saved or sent: a buffer comes in, a few numbers go out. Pure (test/engines26h.test.ts).
export const HEAR_RATE = 16_000;
/** Buffers of any length and rate become pieces of the same length, one every `hop`. */
export function pieces(size: number, hop: number, give: (x: Float32Array) => void) {
  let keep = new Float32Array(size), n = 0, was = 0, soft = 0, at = 0;
  return (data: ArrayLike<number>, rate: number) => {
    const step = rate / HEAR_RATE, k = step > 1.2 ? 0.62 : 1;      // 48,000 or 44,100 numbers a second become 16,000: smoothed a little, then read between two of them
    for (let i = 0; i < data.length; i++) { const x = soft + k * (data[i] - soft); while (at <= 1) { keep[n++] = was + (x - was) * at; at += step; if (n === size) { give(keep); keep = keep.slice(); keep.copyWithin(0, hop, size); n = size - hop; } } at -= 1; was = x; soft = x; }
  };
}
export const loud = (x: Float32Array) => { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * x[i]; return Math.sqrt(s / x.length); };
/** How high a voice sings, in Hz, and how sure that is (0 to 1): the line is compared with itself a moment later (YIN). null while nobody sings. */
export function pitch(x: Float32Array, lo = 75, hi = 1000, rate = HEAR_RATE): { f: number; sure: number } | null {
  if (loud(x) < 0.004) return null; const least = Math.floor(rate / hi), most = Math.min(Math.floor(rate / lo), x.length >> 1), w = x.length - most, d = new Float32Array(most + 2); let run = 0, best = -1, low = 1, lowAt = least;
  for (let t = 1; t <= most + 1; t++) { let s = 0; for (let i = 0; i < w - 1; i++) { const v = x[i] - x[i + t]; s += v * v; } run += s; d[t] = run ? s * t / run : 1; }
  for (let t = least; t <= most; t++) { if (d[t] < low) { low = d[t]; lowAt = t; } if (d[t] < 0.16) { while (t < most && d[t + 1] < d[t]) t++; best = t; break; } } if (best < 0) { if (low > 0.32) return null; best = lowAt; }
  const a = d[best - 1], b = d[best], c = d[best + 1], bend = a + c - 2 * b, at = bend > 0 && best > 1 ? best + Math.max(-0.5, Math.min(0.5, (a - c) / (2 * bend))) : best; return { f: rate / at, sure: Math.max(0, Math.min(1, 1 - b)) };
}
/** How strong each height is: `x` has 2^k numbers, the answer half as many, in steps of rate / x.length Hz. */
export function strengths(x: Float32Array): Float32Array {
  const n = x.length, re = new Float32Array(n), im = new Float32Array(n); for (let i = 0, j = 0; i < n; i++) { re[j] = x[i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1))); let b = n >> 1; while (j & b) { j ^= b; b >>= 1; } j |= b; }
  for (let len = 2; len <= n; len <<= 1) { const h = len >> 1, c = Math.cos(2 * Math.PI / len), s = -Math.sin(2 * Math.PI / len); for (let i = 0; i < n; i += len) { let wr = 1, wi = 0; for (let k = 0; k < h; k++) { const a = i + k, b = a + h, tr = re[b] * wr - im[b] * wi, ti = re[b] * wi + im[b] * wr; re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti; const v = wr * c - wi * s; wi = wr * s + wi * c; wr = v; } } }
  const out = new Float32Array(n >> 1); for (let i = 0; i < out.length; i++) out[i] = re[i] * re[i] + im[i] * im[i]; return out;
}
/** float32 or int16 as the phone sends it. */
export const samples = (b: ArrayBuffer, whole = false): ArrayLike<number> => (whole ? Float32Array.from(new Int16Array(b), v => v / 32768) : new Float32Array(b));
