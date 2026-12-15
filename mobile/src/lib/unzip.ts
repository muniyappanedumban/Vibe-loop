// Reads a .zip somebody picked, without trusting it (WhatsApp chat import). No package: a list of the files inside and a small inflate (RFC 1951).
// Names are never used as paths; a file that says it is bigger than allowed, is locked, or grows past its own size is refused.
export type Reader = { size: number; read: (at: number, len: number) => Promise<Uint8Array> };
export type Entry = { name: string; packed: number; size: number; method: number; at: number };
export class BadZip extends Error {}
const MOST = 20_000, EOCD = 0x06054b50, CENTRAL = 0x02014b50, LOCAL = 0x04034b50;

export async function entries(r: Reader): Promise<Entry[]> {
  const tail = Math.min(r.size, 65_557), t = await r.read(r.size - tail, tail), v = new DataView(t.buffer, t.byteOffset, t.byteLength);
  let e = t.length - 22; while (e >= 0 && v.getUint32(e, true) !== EOCD) e--;
  if (e < 0) throw new BadZip('not a zip');
  const n = v.getUint16(e + 10, true), len = v.getUint32(e + 12, true), at = v.getUint32(e + 16, true);
  if (n > MOST || len > 8_000_000 || at + len > r.size) throw new BadZip('too many files');
  const d = await r.read(at, len), c = new DataView(d.buffer, d.byteOffset, d.byteLength), out: Entry[] = [];
  for (let i = 0, p = 0; i < n; i++) {
    if (p + 46 > d.length || c.getUint32(p, true) !== CENTRAL) throw new BadZip('damaged');
    const flags = c.getUint16(p + 8, true), nl = c.getUint16(p + 28, true), xl = c.getUint16(p + 30, true), cl = c.getUint16(p + 32, true);
    const raw = utf8(d.subarray(p + 46, p + 46 + nl)), name = raw.split(/[\\/]/).pop() ?? '';      // the last part only: "../../x" is just "x"
    const x: Entry = { name, method: c.getUint16(p + 10, true), packed: c.getUint32(p + 20, true), size: c.getUint32(p + 24, true), at: c.getUint32(p + 42, true) };
    if (name && !(flags & 1) && (x.method === 0 || x.method === 8) && x.at + x.packed <= r.size) out.push(x);
    p += 46 + nl + xl + cl;
  }
  return out;
}

/** Where the file's own bytes begin. */
export async function dataAt(r: Reader, e: Entry): Promise<number> {
  const h = await r.read(e.at, 30), v = new DataView(h.buffer, h.byteOffset, h.byteLength);
  if (h.length < 30 || v.getUint32(0, true) !== LOCAL) throw new BadZip('damaged');
  const at = e.at + 30 + v.getUint16(26, true) + v.getUint16(28, true); if (at + e.packed > r.size) throw new BadZip('damaged'); return at;
}
/** One file, whole. `max`: refused when it is, or turns out, bigger. */
export async function bytesOf(r: Reader, e: Entry, max: number): Promise<Uint8Array> {
  if (e.size > max || e.packed > max + 1024) throw new BadZip('too big');
  const b = await r.read(await dataAt(r, e), e.packed);
  if (e.method === 0) { if (b.length !== e.size) throw new BadZip('damaged'); return b; }
  return inflate(b, e.size);
}

type Tree = { n: Uint16Array; s: Uint16Array };
const tree = (l: ArrayLike<number>): Tree => {
  const n = new Uint16Array(16), o = new Uint16Array(16), s = new Uint16Array(l.length); for (let i = 0; i < l.length; i++) n[l[i]]++;
  n[0] = 0; for (let i = 1; i < 16; i++) o[i] = o[i - 1] + n[i - 1]; for (let i = 0; i < l.length; i++) if (l[i]) s[o[l[i]]++] = i; return { n, s };
};
const LB = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258], LX = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DB = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
let fixed: [Tree, Tree] | null = null;
/** The bytes must come to exactly `size`, so a small file can't blow up into a huge one. */
export function inflate(src: Uint8Array, size: number): Uint8Array {
  const out = new Uint8Array(size); let p = 0, w = 0, buf = 0, cnt = 0;
  const bits = (n: number): number => { while (cnt < n) { if (p >= src.length) throw new BadZip('damaged'); buf |= src[p++] << cnt; cnt += 8; } const v = buf & ((1 << n) - 1); buf >>>= n; cnt -= n; return v; };
  const sym = (t: Tree): number => { let code = 0, first = 0, at = 0; for (let i = 1; i < 16; i++) { if (!cnt) { if (p >= src.length) throw new BadZip('damaged'); buf = src[p++]; cnt = 8; } code |= buf & 1; buf >>>= 1; cnt--;
    const c = t.n[i]; if (code - c < first) return t.s[at + code - first]; at += c; first = (first + c) << 1; code <<= 1; } throw new BadZip('damaged'); };
  for (let last = 0; !last;) {
    last = bits(1); const kind = bits(2); let lt: Tree, dt: Tree;
    if (kind === 0) { buf = cnt = 0; const n = src[p] | (src[p + 1] << 8), m = src[p + 2] | (src[p + 3] << 8); p += 4; if ((n ^ m) !== 0xffff || p + n > src.length || w + n > size) throw new BadZip('damaged'); out.set(src.subarray(p, p + n), w); p += n; w += n; continue; }
    if (kind === 1) { if (!fixed) { const l = new Uint8Array(288).fill(8); l.fill(9, 144, 256); l.fill(7, 256, 280); fixed = [tree(l), tree(new Uint8Array(30).fill(5))]; } [lt, dt] = fixed; }
    else if (kind === 2) {
      const hl = bits(5) + 257, hd = bits(5) + 1, hc = bits(4) + 4; if (hl > 286 || hd > 30) throw new BadZip('damaged');
      const cl = new Uint8Array(19); for (let i = 0; i < hc; i++) cl[ORDER[i]] = bits(3); const ct = tree(cl), l = new Uint8Array(hl + hd);
      for (let i = 0; i < hl + hd;) { const s = sym(ct); if (s < 16) { l[i++] = s; continue; } if (s === 16 && !i) throw new BadZip('damaged'); const v = s === 16 ? l[i - 1] : 0; let n = s === 16 ? 3 + bits(2) : s === 17 ? 3 + bits(3) : 11 + bits(7); if (i + n > hl + hd) throw new BadZip('damaged'); while (n--) l[i++] = v; }
      lt = tree(l.subarray(0, hl)); dt = tree(l.subarray(hl));
    } else throw new BadZip('damaged');
    for (;;) { const s = sym(lt); if (s === 256) break; if (s < 256) { if (w >= size) throw new BadZip('too big'); out[w++] = s; continue; }
      const i = s - 257; if (i > 28) throw new BadZip('damaged'); let n = LB[i] + bits(LX[i]); const j = sym(dt); if (j > 29) throw new BadZip('damaged');
      const back = DB[j] + bits(j < 4 ? 0 : (j >> 1) - 1); if (back > w || w + n > size) throw new BadZip('damaged'); while (n--) { out[w] = out[w - back]; w++; } }
  }
  if (w !== size) throw new BadZip('damaged'); return out;
}

/** Text of a file that may not be whole UTF-8; a broken piece becomes one mark instead of an error. */
export function utf8(b: Uint8Array): string {
  let s = '', u: number[] = []; const put = () => { s += String.fromCharCode.apply(null, u); u = []; };
  for (let i = b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf ? 3 : 0; i < b.length;) {
    const c = b[i++]; let n = c < 0x80 ? 0 : c >= 0xc2 && c < 0xe0 ? 1 : c >= 0xe0 && c < 0xf0 ? 2 : c >= 0xf0 && c < 0xf5 ? 3 : -1; let v = n === 0 ? c : n === 1 ? c & 31 : n === 2 ? c & 15 : c & 7;
    if (n < 0) v = 0xfffd; else for (; n > 0; n--) { if ((b[i] & 0xc0) !== 0x80) { v = 0xfffd; break; } v = (v << 6) | (b[i++] & 63); }
    if (v > 0xffff) { v -= 0x10000; u.push(0xd800 + (v >> 10), 0xdc00 + (v & 1023)); } else u.push(v);
    if (u.length > 4000) put();
  }
  put(); return s;
}
