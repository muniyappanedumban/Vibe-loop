// PBKDF2-HMAC-SHA512 for a 32-byte key, for phones without a faster one: the padded key is worked in once and nothing is allocated per round,
// so a round is two blocks of SHA-512 instead of four. The numbers are the standard ones (test/kdf512.test.ts compares with Node's own).
// Words are pairs of 32-bit halves: [high, low, high, low, …].
import nacl from 'tweetnacl';
const K = new Int32Array([1116352408, -685199838, 1899447441, 602891725, -1245643825, -330482897, -373957723, -2121671748, 961987163, -213338824, 1508970993, -1241133031, -1841331548, -1357295717, -1424204075, -630357736, -670586216, -1560083902, 310598401, 1164996542, 607225278, 1323610764, 1426881987, -704662302, 1925078388, -226784913, -2132889090, 991336113, -1680079193, 633803317, -1046744716, -815192428, -459576895, -1628353838, -272742522, 944711139, 264347078, -1953704523, 604807628, 2007800933, 770255983, 1495990901, 1249150122, 1856431235, 1555081692, -1119749164, 1996064986, -2096016459, -1740746414, -295247957, -1473132947, 766784016, -1341970488, -1728372417, -1084653625, -1091629340, -958395405, 1034457026, -710438585, -1828018395, 113926993, -536640913, 338241895, 168717936, 666307205, 1188179964, 773529912, 1546045734, 1294757372, 1522805485, 1396182291, -1651133473, 1695183700, -1951439906, 1986661051, 1014477480, -2117940946, 1206759142, -1838011259, 344077627, -1564481375, 1290863460, -1474664885, -1136513023, -1035236496, -789014639, -949202525, 106217008, -778901479, -688958952, -694614492, 1432725776, -200395387, 1467031594, 275423344, 851169720, 430227734, -1194143544, 506948616, 1363258195, 659060556, -544281703, 883997877, -509917016, 958139571, -976659869, 1322822218, -482243893, 1537002063, 2003034995, 1747873779, -692930397, 1955562222, 1575990012, 2024104815, 1125592928, -2067236844, -1578062990, -1933114872, 442776044, -1866530822, 593698344, -1538233109, -561857047, -1090935817, -1295615723, -965641998, -479046869, -903397682, -366583396, -779700025, 566280711, -354779690, -840897762, -176337025, -294727304, 116418474, 1914138554, 174292421, -1563912026, 289380356, -1090974290, 460393269, 320620315, 685471733, 587496836, 852142971, 1086792851, 1017036298, 365543100, 1126000580, -1676669620, 1288033470, -885112138, 1501505948, -60457430, 1607167915, 987167468, 1816402316, 1246189591]);
const H0 = new Int32Array([1779033703, -205731576, -1150833019, -2067093701, 1013904242, -23791573, -1521486534, 1595750129, 1359893119, -1377402159, -1694144372, 725511199, 528734635, -79577749, 1541459225, 327033209]);
const W = new Int32Array(160);

/** One block: st (16 halves) and the 32 halves in W[0..31] → out. */
function block(st: Int32Array, out: Int32Array): void {
  for (let i = 32; i < 160; i += 2) {
    let h = W[i - 30], l = W[i - 29];
    const ah = ((h >>> 1) | (l << 31)) ^ ((h >>> 8) | (l << 24)) ^ (h >>> 7), al = ((l >>> 1) | (h << 31)) ^ ((l >>> 8) | (h << 24)) ^ ((l >>> 7) | (h << 25));
    h = W[i - 4]; l = W[i - 3];
    const bh = ((h >>> 19) | (l << 13)) ^ ((l >>> 29) | (h << 3)) ^ (h >>> 6), bl = ((l >>> 19) | (h << 13)) ^ ((h >>> 29) | (l << 3)) ^ ((l >>> 6) | (h << 26));
    const lo = (al >>> 0) + (bl >>> 0) + (W[i - 13] >>> 0) + (W[i - 31] >>> 0);
    W[i + 1] = lo | 0; W[i] = (ah + bh + W[i - 14] + W[i - 32] + ((lo / 4294967296) | 0)) | 0;
  }
  let ah = st[0], al = st[1], bh = st[2], bl = st[3], ch = st[4], cl = st[5], dh = st[6], dl = st[7], eh = st[8], el = st[9], fh = st[10], fl = st[11], gh = st[12], gl = st[13], hh = st[14], hl = st[15];
  for (let i = 0; i < 160; i += 2) {
    const s1h = ((eh >>> 14) | (el << 18)) ^ ((eh >>> 18) | (el << 14)) ^ ((el >>> 9) | (eh << 23)), s1l = ((el >>> 14) | (eh << 18)) ^ ((el >>> 18) | (eh << 14)) ^ ((eh >>> 9) | (el << 23));
    let lo = (hl >>> 0) + (s1l >>> 0) + ((gl ^ (el & (fl ^ gl))) >>> 0) + (K[i + 1] >>> 0) + (W[i + 1] >>> 0);
    const t1h = (hh + s1h + (gh ^ (eh & (fh ^ gh))) + K[i] + W[i] + ((lo / 4294967296) | 0)) | 0, t1l = lo | 0;
    const s0h = ((ah >>> 28) | (al << 4)) ^ ((al >>> 2) | (ah << 30)) ^ ((al >>> 7) | (ah << 25)), s0l = ((al >>> 28) | (ah << 4)) ^ ((ah >>> 2) | (al << 30)) ^ ((ah >>> 7) | (al << 25));
    const mh = (ah & bh) | (ch & (ah | bh)), ml = (al & bl) | (cl & (al | bl));
    hh = gh; hl = gl; gh = fh; gl = fl; fh = eh; fl = el;
    lo = (dl >>> 0) + (t1l >>> 0); el = lo | 0; eh = (dh + t1h + (lo > 4294967295 ? 1 : 0)) | 0;
    dh = ch; dl = cl; ch = bh; cl = bl; bh = ah; bl = al;
    lo = (t1l >>> 0) + (s0l >>> 0) + (ml >>> 0); al = lo | 0; ah = (t1h + s0h + mh + ((lo / 4294967296) | 0)) | 0;
  }
  const add = (i: number, h: number, l: number) => { const lo = (st[i + 1] >>> 0) + (l >>> 0); out[i + 1] = lo | 0; out[i] = (st[i] + h + (lo > 4294967295 ? 1 : 0)) | 0; };
  add(0, ah, al); add(2, bh, bl); add(4, ch, cl); add(6, dh, dl); add(8, eh, el); add(10, fh, fl); add(12, gh, gl); add(14, hh, hl);
}
const word = (b: Uint8Array, i: number) => (b[i] << 24) | (b[i + 1] << 16) | (b[i + 2] << 8) | b[i + 3];

/** `key`: at most 128 bytes (a longer one is hashed first by the caller); `first`: U1, 64 bytes. Returns the first 32 bytes after `rounds` rounds. */
export async function stretch(key: Uint8Array, first: Uint8Array, rounds: number, onPart?: (part: number) => void): Promise<Uint8Array> {
  const pad = new Uint8Array(128); pad.set(key); const inner = new Int32Array(16), outer = new Int32Array(16), u = new Int32Array(16), t = new Int32Array(16);
  for (let i = 0; i < 32; i++) W[i] = word(pad, i * 4) ^ 0x36363636; block(H0, inner);
  for (let i = 0; i < 32; i++) W[i] = word(pad, i * 4) ^ 0x5c5c5c5c; block(H0, outer);
  for (let i = 0; i < 16; i++) t[i] = u[i] = word(first, i * 4);
  // what follows the 64 bytes is always the same: the end mark, zeros and the length (128 + 64 bytes)
  const rest = () => { W[16] = 0x80000000 | 0; for (let i = 17; i < 31; i++) W[i] = 0; W[31] = 1536; };
  for (let n = 1; n < rounds; n++) {
    for (let i = 0; i < 16; i++) W[i] = u[i]; rest(); block(inner, u);
    for (let i = 0; i < 16; i++) W[i] = u[i]; rest(); block(outer, u);
    for (let i = 0; i < 16; i++) t[i] ^= u[i];
    if (n % 2000 === 0) { onPart?.(n / rounds); await new Promise(r => setTimeout(r, 0)); }
  }
  const out = new Uint8Array(32); for (let i = 0; i < 32; i++) out[i] = t[i >> 2] >>> (24 - 8 * (i & 3)); return out;
}

const BLOCK = 128;
function hmac(key: Uint8Array, msg: Uint8Array): Uint8Array {
  const pad = new Uint8Array(BLOCK); pad.set(key);
  const inner = new Uint8Array(BLOCK + msg.length); inner.set(pad.map(b => b ^ 0x36)); inner.set(msg, BLOCK);
  const ih = nacl.hash(inner); const outer = new Uint8Array(BLOCK + ih.length); outer.set(pad.map(b => b ^ 0x5c)); outer.set(ih, BLOCK);
  return nacl.hash(outer);
}
export async function deriveKey(p: Uint8Array, salt: Uint8Array, rounds: number, onPart?: (part: number) => void): Promise<Uint8Array> {
  const key = p.length > BLOCK ? nacl.hash(p) : p; const s1 = new Uint8Array(salt.length + 4); s1.set(salt); s1[salt.length + 3] = 1;
  return stretch(key, hmac(key, s1), rounds, onPart);
}
