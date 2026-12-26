// The shared board's rules without a screen (server: shared_board.py; test/sharedBoard.test.ts). Every mark is closed with the board's key on the phone; the server only passes it on.
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';
import { thin, type Pt } from '../lib/drawPath';
const { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } = naclUtil;

/** drawGlow: k = the pen, m = how many times it is turned round the middle, f = seconds until it fades, t = when it was drawn. All sealed with the line; a phone that doesn't know them shows a plain line. */
export type Glow = { k?: 'neon' | 'rainbow'; m?: number; f?: number; t?: number };
export type Mark = { ref: string; by: string; c: string; w: number; p: Pt[]; s?: string } & Glow;      // s: words, at p[0]. w: the part of the board's width
export type Sealed = { ref: string; by: string; box: string };
export const RATIO = 4 / 3, MAX_PTS = 300, MAX_WORDS = 120, PAPER = '#FFFFFF';
export const PENS = ['#0E1838', '#E4572E', '#2F6FED', '#FFD24A', '#1FA2A6', '#6A5BE8', '#EE7FA8', '#FFFFFF'];      // white covers a mistake on the white board
export const WIDTHS: [string, number][] = [['S', 0.006], ['M', 0.012], ['L', 0.03]];

const hex = (n: number) => Array.from(nacl.randomBytes(n), b => b.toString(16).padStart(2, '0')).join('');
export const newBoard = () => ({ id: hex(8), key: encodeBase64(nacl.randomBytes(nacl.secretbox.keyLength)) });
export const newRef = () => hex(8);
/** What is sealed to a person's devices. The board's id is inside, so an old key can't be passed off as this one's. */
export const keyNote = (id: string, key: string) => JSON.stringify({ board: id, k: key });
export function readKeyNote(id: string, text: string | null): string | null {
  try { const v = JSON.parse(text ?? ''); return v.board === id && typeof v.k === 'string' && decodeBase64(v.k).length === nacl.secretbox.keyLength ? v.k : null; } catch { return null; }
}
const num = (n: unknown) => typeof n === 'number' && Number.isFinite(n) && n >= 0 && n <= 1;
const round = (n: number) => Number(Math.max(0, Math.min(1, n)).toFixed(4));
const whole = (n: unknown, lo: number, hi: number): n is number => typeof n === 'number' && Number.isInteger(n) && n >= lo && n <= hi;
/** Only what is known and inside its limits; anything else in a sealed line is left out, never an error. */
export const cleanGlow = (g?: Glow | null): Glow => ({ ...(g?.k === 'neon' || g?.k === 'rainbow' ? { k: g.k } : {}), ...(whole(g?.m, 2, 10) ? { m: g!.m } : {}), ...(whole(g?.f, 1, 60) && whole(g?.t, 1, 9e15) ? { f: g!.f, t: g!.t } : {}) });
/** How long a line still stays, in ms; Infinity: until somebody cleans the board. */
export const stays = (m: Mark, now: number) => (m.f && m.t ? m.t + (m.f + 1) * 1000 - now : Infinity);
/** Neon only glows on dark paper: with one neon line on the board everybody sees dark paper, and the two inks that would be lost there change places. */
export const isNight = (list: Mark[], pen?: string) => pen === 'neon' || list.some(m => m.k === 'neon');
export const NIGHT = '#0D0A1C';
export const inkOn = (c: string, night: boolean) => (night ? (c.toUpperCase() === '#0E1838' ? '#FFFFFF' : c.toUpperCase() === '#FFFFFF' ? NIGHT : c) : c);
/** A rainbow line in pieces of one colour each. */
export function rainbow(p: Pt[], turn: number, most = 24): { p: Pt[]; c: string }[] { const n = Math.min(most, Math.max(1, p.length - 1)), out = []; for (let i = 0; i < n; i++) { const a = Math.floor((i * (p.length - 1)) / n), b = Math.floor(((i + 1) * (p.length - 1)) / n); out.push({ p: p.slice(a, b + 1), c: `hsl(${Math.round(turn + (i * 300) / most) % 360}, 95%, 58%)` }); } return out; }
/** Nothing to keep: null. */
export function makeMark(by: string, c: string, w: number, p: Pt[], s?: string, glow?: Glow): Mark | null {
  const words = s?.trim().slice(0, MAX_WORDS); if (!p.length || (s !== undefined && !words)) return null;
  const pts = (words ? p.slice(0, 1) : p.length === 1 ? [p[0], p[0]] : thin(p, 0.004, MAX_PTS)).map(([x, y]) => [round(x), round(y)] as Pt);
  return { ref: newRef(), by, c, w, p: pts, ...(words ? { s: words } : cleanGlow(glow)) };
}
export function sealMark(id: string, key: string, m: Mark): string {
  const nonce = nacl.randomBytes(nacl.secretbox.nonceLength), out = nacl.secretbox(decodeUTF8(JSON.stringify({ b: id, r: m.ref, u: m.by, c: m.c, w: m.w, p: m.p, ...(m.s ? { s: m.s } : cleanGlow(m)) })), nonce, decodeBase64(key));
  const all = new Uint8Array(nonce.length + out.length); all.set(nonce); all.set(out, nonce.length); return encodeBase64(all);
}
/** null: another key, or not what the server says it is (whose, which, which board), or not a mark. */
export function openMark(id: string, key: string, x: Sealed): Mark | null {
  try {
    const all = decodeBase64(x.box), n = nacl.secretbox.nonceLength, raw = nacl.secretbox.open(all.slice(n), all.slice(0, n), decodeBase64(key)); if (!raw) return null;
    const v = JSON.parse(encodeUTF8(raw));
    if (v.b !== id || v.r !== x.ref || v.u !== x.by || !/^#[0-9A-Fa-f]{6}$/.test(v.c) || !num(v.w) || !Array.isArray(v.p) || !v.p.length || v.p.length > MAX_PTS || !v.p.every((q: any) => Array.isArray(q) && q.length === 2 && q.every(num))) return null;
    if (v.s !== undefined && (typeof v.s !== 'string' || v.s.length > MAX_WORDS)) return null;
    return { ref: x.ref, by: x.by, c: v.c, w: v.w, p: v.p, ...(v.s ? { s: v.s } : cleanGlow(v)) };
  } catch { return null; }
}
/** A mark that came twice stays once. */
export const addMark = (list: Mark[], m: Mark) => (list.some(x => x.ref === m.ref) ? list : [...list, m]);
export const lastOf = (list: Mark[], me: string) => [...list].reverse().find(x => x.by === me) ?? null;
/** The board beside its buttons: as wide as the page allows and never taller than the room that is left. */
export const boardSize = (winW: number, winH: number, rest: number) => { const w = Math.max(200, Math.min(winW - 32, 620, (winH - rest) / RATIO)); return { w: Math.round(w), h: Math.round(w * RATIO) }; };
