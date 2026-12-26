// The rules of the new engines (owner yes 26 Dec 2026, backend/app/engines26.py; all OFF). No phone and no network here, so all of it is tested (test/engines26.test.ts).

// ---------------------------------------------------------------- private numbers in a message (privateGuard)
export type PrivateKind = 'card' | 'aadhaar' | 'pan' | 'code';
export type Found = { kind: PrivateKind; at: number; text: string };
const digits = (s: string) => s.replace(/\D/g, '');
/** The digits of our own scripts read as 0 to 9, one for one, so every place in the text stays where it is. */
export const plain = (s: string) => s.replace(/[०-९০-৯੦-੯૦-૯୦-୯௦-௯౦-౯೦-೯൦-൯٠-٩۰-۹]/g, c => { const n = c.charCodeAt(0); return String(n < 0x0900 ? n & 15 : (n & 15) - 6); });
/** The numbers payment cards really start with, by length: without this an order number or a phone's own serial number would pass too. */
const CARD = /^(?:4\d{12}(?:\d{3}){0,2}|(?:5[0-8]|6\d|2[2-7]|35|8[12])\d{14}|(?:5[06]|6\d)\d{17}|3[47]\d{13}|3[068]\d{12})$/;
/** A payment card: its start, its length and its check digit are right. */
export function cardOk(s: string): boolean {
  const d = digits(s); if (!CARD.test(d) || /^(\d)\1+$/.test(d)) return false; let sum = 0;
  for (let i = 0; i < d.length; i++) { let n = +d[d.length - 1 - i]; if (i % 2) { n *= 2; if (n > 9) n -= 9; } sum += n; }
  return sum % 10 === 0;
}
const D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
  [5, 9, 8, 7, 6, 0, 4, 3, 2, 1], [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]];
const P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1], [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]];
/** Twelve digits whose last one is the right check digit (Verhoeff), never starting with 0 or 1. */
export function aadhaarOk(s: string): boolean {
  const d = digits(s); if (!/^[2-9]\d{11}$/.test(d) || /^(\d)\1+$/.test(d)) return false; let c = 0;
  for (let i = 0; i < 12; i++) c = D[c][P[i % 8][+d[11 - i]]];
  return c === 0;
}
const RUN = /(?<![\d+])\d+(?:[ -]\d+)*/g, SHAPES = new Set(['4-4-4', '4-4-4-4', '4-6-5', '4-6-4', '4-4-4-4-3']);
const NAMED = /aadha+r|\buid\b|ஆதார்|आधार|ఆధార్|ಆಧಾರ್|ആധാർ|আধার|આધાર/i, BILL = /\b(?:utr|rrn|ref(?:erence)?|txn|transaction|order|awb|tracking|invoice|bill|imei)\b[^\d\n]{0,14}$/i;
const PAN = /(?<![A-Za-z0-9])[A-Za-z]{3}[ABCFGHJLPTabcfghjlpt][A-Za-z]\d{4}[A-Za-z](?![A-Za-z0-9])/g;
const WORD = /\b(?:otp|one[- ]?time[- ]?(?:password|passcode|code|pin)|(?:verification|login|security) code|(?:upi|atm|card) pin|mpin|cvv|cvc)\b|ஓடிபி|ओटीपी|ఓటీపీ|ಒಟಿಪಿ|ഒടിപി|ওটিপি|ઓટીપી/gi;
const AFTER = /^((?:[^\d\n.!?]|[.!?](?=[\s.]*\d)){0,24})(\d{3}[ -]\d{3}|\d{3,8})(?!\d)/, BEFORE = /(?<![\d-])(\d{3}[ -]\d{3}|\d{4,8})(\s{1,2}(?:(?:is|=|-|:)\s*)?(?:(?:your|the|my|ur)\s+)?(?:\p{L}+\s+)?)$/u;
const LINK = /https?:\/\/\S+/g;
/** What is private in these words, in the order it stands there. Phone numbers, bank transfer numbers and order numbers are left alone: people share those on purpose. Numbers inside a link are the link's own. */
export function findPrivate(text: string): Found[] {
  const t = plain(text.slice(0, 8000)).replace(LINK, m => ' '.repeat(m.length)); const out: Found[] = []; const free = (at: number, n: number) => !out.some(f => at < f.at + f.text.length && f.at < at + n);
  const put = (kind: PrivateKind, at: number, n: number) => { if (free(at, n)) out.push({ kind, at, text: text.slice(at, at + n) }); };
  for (const m of t.matchAll(RUN)) {
    const g = [...m[0].matchAll(/\d+/g)].map(x => ({ at: m.index! + x.index!, end: m.index! + x.index! + x[0].length, n: x[0].length }));
    for (let i = 0; i < g.length; i++) for (let j = Math.min(g.length - 1, i + 18); j >= i; j--) {
      const shape = g.slice(i, j + 1).map(x => x.n).join('-'), whole = i === 0 && j === g.length - 1; if (i !== j && !whole && !SHAPES.has(shape)) continue;
      const at = g[i].at, raw = t.slice(at, g[j].end), d = digits(raw); if (d.length < 12 || d.length > 19) continue;
      const before = t.slice(Math.max(0, at - 40), at), phone = /^91[6-9]\d{9}$/.test(d) && shape !== '4-4-4', bill = BILL.test(before) && !/card|debit|credit/i.test(before);
      const kind: PrivateKind | null = d.length === 12 ? (aadhaarOk(d) && ((!phone && !bill) || NAMED.test(t)) ? 'aadhaar' : null) : cardOk(d) && !bill ? 'card' : null;
      if (kind) { put(kind, at, raw.length); i = j; break; }
    }
  }
  for (const m of t.matchAll(PAN)) put('pan', m.index!, m[0].length);
  for (const m of t.matchAll(WORD)) {
    const end = m.index! + m[0].length, a = AFTER.exec(t.slice(end, end + 48)); if (a && (a[2].length > 3 || /^c/i.test(m[0]))) { put('code', end + a[1].length, a[2].length); continue; }
    const from = Math.max(0, m.index! - 60), b = BEFORE.exec(t.slice(from, m.index!)); if (b) put('code', from + b.index, b[1].length);
  }
  return out.sort((a, b) => a.at - b.at);
}
/** The same words with the private parts hidden. The last four stay for a card or Aadhaar, so both people know which one is meant; a code shows nothing. */
export function hidePrivate(text: string): string {
  let out = '', from = 0;
  for (const f of findPrivate(text)) { let left = f.kind === 'code' ? 0 : f.kind === 'pan' ? 2 : 4; const s = [...f.text].reverse().map(c => (/[\p{L}\p{N}]/u.test(c) ? (left-- > 0 ? c : '•') : c)).reverse().join(''); out += text.slice(from, f.at) + s; from = f.at + f.text.length; }
  return out + text.slice(from);
}

// ---------------------------------------------------------------- cards inside a chat message (touchMessages, stickerBounce, beatMaker, kolamMaker, gameMaker)
export const TOUCHES = { heart: [0, 90, 110, 140, 520, 90, 110, 140, 520, 90, 110, 140], knock: [0, 70, 130, 70, 130, 70], hug: [0, 700], rain: [0, 25, 90, 20, 60, 30, 120, 20, 50, 25, 80, 30, 110, 20, 60, 25], wave: [0, 60, 80, 120, 80, 200, 80, 120, 80, 60] } as const;
export type Touch = keyof typeof TOUCHES;
/** The same rhythm with shorter shakes, for a person who chose light vibration. */
export const gentle = (p: readonly number[]): number[] => p.map((ms, i) => { const on = i % 2 === 1 ? Math.max(12, Math.round(ms * 0.4)) : 0; return i % 2 ? on : i === 0 ? ms : ms + p[i - 1] - Math.max(12, Math.round(p[i - 1] * 0.4)); });
/** When each beat starts and how long it lasts, so the picture moves with the vibration. */
export const pulses = (p: readonly number[]): { at: number; ms: number }[] => { const out: { at: number; ms: number }[] = []; let at = 0; p.forEach((ms, i) => { if (i % 2) out.push({ at, ms }); at += ms; }); return out; };
export const BOUNCE = ['ball', 'heart', 'star', 'drop', 'leaf'] as const;
export type BounceKind = typeof BOUNCE[number];
export const touchToken = (k: Touch) => `[[touch:${k}]]`;
export const bounceToken = (k: BounceKind, n: number) => `[[bounce:${k}|${Math.max(3, Math.min(14, Math.round(n)))}]]`;
export type KolamSpec = { seed: number; n: number; style: KolamStyle; look: number };
/** A beat as eight characters: one bit for every square. */
export const beatToken = (b: Beat) => `[[beat:${Math.round(b.bpm)}|${b.grid.map(r => parseInt(r.map(x => (x ? '1' : '0')).join(''), 2).toString(16).padStart(2, '0')).join('')}]]`;
export const kolamToken = (k: KolamSpec) => `[[kolam:${k.seed >>> 0}|${k.n}|${k.style === 'one' ? 'o' : 'm'}${k.look}]]`;
export const gameToken = (id: string) => `[[game:${id}]]`;
/** A singing lesson: which one, in which raga, on which Sa (swara.ts); and a deck of study cards on the server (deck_share.py). */
export type SwaraAt = { lesson: number; raga: number; sa: number };
export const swaraToken = (a: SwaraAt) => `[[swara:${a.lesson}.${a.raga}.${a.sa}]]`;
export const deckToken = (id: string) => `[[deck:${id}]]`;
/** Beat relay: a beat of which the first `done` rings are filled, one by each friend. Duet line: 48 heights of a friend's singing, never the voice. */
export const LINE_STEPS = 48; const HIGH = '0123456789abcdefghijklmnopqrstuvwxyz';
export const relayToken = (b: Beat, done: number) => `[[relay:${beatToken(b).slice(7, -2)}|${done}]]`;
export const lineToken = (l: number[]) => `[[line:${l.map(v => (v < 0 ? '-' : HIGH[v])).join('')}]]`;
export type EngineCard = { t: 'relay'; beat: Beat; done: number } | { t: 'line'; line: number[] } | { t: 'game'; id: string } | { t: 'deck'; id: string } | { t: 'swara'; at: SwaraAt } | { t: 'touch'; k: Touch } | { t: 'bounce'; k: BounceKind; n: number } | { t: 'beat'; beat: Beat } | ({ t: 'kolam' } & KolamSpec);
/** "112|8a25aa92" as a beat, null when it is not one or empty. */
function beatOf(w: string): Beat | null {
  const m = /^(\d{2,3})\|([0-9a-f]{8})$/.exec(w); if (!m) return null; const bpm = +m[1], hex = m[2]; return bpm >= 60 && bpm <= 160 && hex !== '00000000' ? { bpm, grid: TRACKS.map((_, i) => [...parseInt(hex.slice(i * 2, i * 2 + 2), 16).toString(2).padStart(STEPS, '0')].map(c => c === '1')) } : null;
}
/** null for everything that is not exactly one of these cards: a changed card is shown as plain words. Nothing here is a file: the phone that gets it draws the kolam and plays the beat itself, also in an encrypted chat. */
export function parseEngine(text: string | null | undefined): EngineCard | null {
  const s = text ?? ''; if (s.length > 57 || !s.startsWith('[[')) return null; let m = /^\[\[touch:([a-z]{3,6})\]\]$/.exec(s);
  if (m) return Object.hasOwn(TOUCHES, m[1]) ? { t: 'touch', k: m[1] as Touch } : null;
  m = /^\[\[game:(mg_[0-9a-f]{12})\]\]$/.exec(s); if (m) return { t: 'game', id: m[1] };
  m = /^\[\[deck:(dk_[0-9a-f]{12})\]\]$/.exec(s); if (m) return { t: 'deck', id: m[1] };
  m = /^\[\[swara:([0-5])\.([0-5])\.(\d|1[01])\]\]$/.exec(s); if (m) return { t: 'swara', at: { lesson: +m[1], raga: +m[2], sa: +m[3] } };
  m = /^\[\[bounce:([a-z]{4,5})\|(\d{1,2})\]\]$/.exec(s); if (m) { const n = +m[2]; return (BOUNCE as readonly string[]).includes(m[1]) && n >= 3 && n <= 14 ? { t: 'bounce', k: m[1] as BounceKind, n } : null; }
  m = /^\[\[beat:([^\]]+)\]\]$/.exec(s); if (m) { const beat = beatOf(m[1]); return beat ? { t: 'beat', beat } : null; }
  m = /^\[\[relay:([^\]]+)\|([1-4])\]\]$/.exec(s); if (m) { const beat = beatOf(m[1]), done = +m[2]; return beat && beat.grid.every((r, i) => r.some(Boolean) === i < done) ? { t: 'relay', beat, done } : null; }
  m = /^\[\[line:([0-9a-z-]{48})\]\]$/.exec(s); if (m) { const line = [...m[1]].map(c => HIGH.indexOf(c)); return line.filter(v => v >= 0).length > 7 ? { t: 'line', line } : null; }
  m = /^\[\[kolam:(\d{1,10})\|(4|6|8|10)\|([om])(\d)\]\]$/.exec(s); return m && +m[1] < 2 ** 32 ? { t: 'kolam', seed: +m[1], n: +m[2], style: m[3] === 'o' ? 'one' : 'mirror', look: +m[4] } : null;
}

// ---------------------------------------------------------------- things that fall and bounce
export type Body = { x: number; y: number; vx: number; vy: number; r: number };
export const throwUp = (bs: Body[], rnd: () => number = Math.random): Body[] => bs.map(b => ({ ...b, vy: -(4 + rnd() * 5), vx: (rnd() - 0.5) * 7 }));
export const dropIn = (n: number, w: number, rnd: () => number = Math.random): Body[] => Array.from({ length: n }, (_, i) => { const r = 11 + rnd() * 7; return { r, x: r + rnd() * Math.max(1, w - 2 * r), y: -r - i * 14, vx: (rnd() - 0.5) * 3, vy: 0 }; });
/** One step of 1/60 s in a box. The bodies are changed in place: nothing is made new sixty times a second. True while something still moves. `side` pulls to the right (+) or left (-), like a phone that is held at an angle. */
export function step(bs: Body[], w: number, h: number, side = 0): boolean {
  let moves = false;
  for (const b of bs) { b.vy += 0.42; b.vx += side; b.x += b.vx; b.y += b.vy; }
  for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) {
    const a = bs[i], b = bs[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy), gap = a.r + b.r - d; if (gap <= 0) continue;
    const nx = d ? dx / d : 0, ny = d ? dy / d : 1; a.x -= nx * gap / 2; a.y -= ny * gap / 2; b.x += nx * gap / 2; b.y += ny * gap / 2;
    const v = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny; if (v < 0) { const k = -v * 0.75; a.vx -= k * nx; a.vy -= k * ny; b.vx += k * nx; b.vy += k * ny; }
  }
  for (const b of bs) {
    if (b.x < b.r) { b.x = b.r; b.vx = Math.abs(b.vx) * 0.6; } else if (b.x > w - b.r) { b.x = w - b.r; b.vx = -Math.abs(b.vx) * 0.6; }
    if (b.y > h - b.r) { b.y = h - b.r; b.vy = Math.abs(b.vy) < 1.2 ? 0 : -Math.abs(b.vy) * 0.55; b.vx *= 0.9; }
    if (Math.abs(b.vx) > 0.15 || Math.abs(b.vy) > 0.9 || b.y < 0) moves = true;
  }
  return moves;
}
/** The whole fall worked out at once, a picture every 1/30 s, so the phone can play it by itself and it never stutters while the chat is busy. The last picture is where everything rests. */
export function simulate(from: Body[], w: number, h: number, side = 0, seconds = 4): Body[][] {
  const bs = from.map(b => ({ ...b })), out: Body[][] = [bs.map(b => ({ ...b }))]; const n = Math.round(seconds * 30);
  for (let i = 0; i < n; i++) { step(bs, w, h, side); const moves = step(bs, w, h, side); out.push(bs.map(b => ({ ...b }))); if (!moves) break; }
  return out;
}

// ---------------------------------------------------------------- kolam (kolamMaker)
/** Numbers that repeat for one seed, so a pattern can be drawn again at any size. */
export function seeded(seed: number): () => number { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** The same name always gives the same number, in every script, with or without capitals and spaces around it. */
export const seedOf = (word: string): number => { let h = 2166136261; for (const c of word.normalize('NFC').trim().toLowerCase()) { h ^= c.codePointAt(0)!; h = Math.imul(h, 16777619); } return h >>> 0; };
export type KolamStyle = 'one' | 'mirror';
export type Kolam = { size: number; dots: [number, number][]; lines: string[]; lens: number[] };
/** A curve between two edge points of the grid: a quarter circle inside a cell, a half circle round the outside of an edge dot, or three quarters round a corner dot. */
type Arc = { a: number; b: number; turn: 0.5 | 1 | 1.5 };
/** Every cell joins the middles of its four sides in two pairs; outside the grid the line turns back round the last dots, so no line ever ends. */
function arcsOf(g: boolean[][]): Arc[] {
  const n = g.length, H = (i: number, j: number) => i * n + j, V = (i: number, j: number) => (n + 1) * n + i * (n + 1) + j; const out: Arc[] = []; const put = (a: number, b: number, turn: Arc['turn'] = 0.5) => { out.push({ a, b, turn }); };
  g.forEach((r, i) => r.forEach((c, j) => { const T = H(i, j), B = H(i + 1, j), L = V(i, j), R = V(i, j + 1); if (c) { put(T, L); put(B, R); } else { put(T, R); put(B, L); } }));
  for (let k = 2; k < n; k += 2) { put(H(0, k - 1), H(0, k), 1); put(H(n, k - 1), H(n, k), 1); put(V(k - 1, 0), V(k, 0), 1); put(V(k - 1, n), V(k, n), 1); }
  put(H(0, 0), V(0, 0), 1.5); put(H(0, n - 1), V(0, n), 1.5); put(H(n, 0), V(n - 1, 0), 1.5); put(H(n, n - 1), V(n - 1, n), 1.5); return out;
}
/** The closed lines: for each one its curves in order, and the point each curve starts from. Every point has exactly two curves. */
function linesOf(arcs: Arc[]): [Arc, number][][] {
  const at: number[][] = []; arcs.forEach((x, i) => { (at[x.a] ??= []).push(i); (at[x.b] ??= []).push(i); }); const used = new Uint8Array(arcs.length), out: [Arc, number][][] = [];
  for (let first = 0; first < arcs.length; first++) { if (used[first]) continue; const line: [Arc, number][] = []; let i = first, p = arcs[first].a;
    while (!used[i]) { used[i] = 1; line.push([arcs[i], p]); p = arcs[i].a === p ? arcs[i].b : arcs[i].a; const two = at[p]; i = two[0] === i ? two[1] : two[0]; } out.push(line); }
  return out;
}
/** How many closed lines there are, without walking along them: asked many times while lines are joined. */
function howMany(arcs: Arc[]): number {
  const up = new Int16Array(arcs.length); for (let i = 0; i < up.length; i++) up[i] = i; let c = arcs.length; const top = (i: number) => { while (up[i] !== i) { up[i] = up[up[i]]; i = up[i]; } return i; };
  for (const x of arcs) { const a = top(x.a), b = top(x.b); if (a !== b) { up[a] = b; c--; } } return c;
}
/** mirror: the same left and right, top and bottom. one: the same after every quarter turn, and its lines are joined until one is left, the kind that is drawn without lifting the hand. */
function pattern(seed: number, n: number, style: KolamStyle): boolean[][] {
  const rnd = seeded(seed), h = n / 2, q = Array.from({ length: h }, () => Array.from({ length: h }, () => rnd() < 0.5));
  if (style === 'mirror') return Array.from({ length: n }, (_, i) => Array.from({ length: n }, (_x, j) => { const top = i < h, left = j < h, c = q[top ? i : n - 1 - i][left ? j : n - 1 - j]; return top === left ? c : !c; }));      // a mirror turns the two curves of a cell around
  const g = Array.from({ length: n }, () => Array<boolean>(n).fill(false)); const four = (i: number, j: number, f: (i: number, j: number, k: number) => void) => { for (let k = 0; k < 4; k++) { f(i, j, k); [i, j] = [j, n - 1 - i]; } };
  const flip = (i: number, j: number) => four(i, j, (x, y) => { g[x][y] = !g[x][y]; }); q.forEach((r, i) => r.forEach((c, j) => four(i, j, (x, y, k) => { g[x][y] = k % 2 ? !c : c; })));
  const cells = Array.from({ length: h * h }, (_, i) => [Math.floor(i / h), i % h]); for (let i = cells.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [cells[i], cells[j]] = [cells[j], cells[i]]; }
  let now = howMany(arcsOf(g)); for (let round = 0; round < 6 && now > 1; round++) for (const [i, j] of cells) { if (now === 1) break; flip(i, j); const c = howMany(arcsOf(g)); if (c < now || (c === now && round % 2 === 1)) now = c; else flip(i, j); }
  return g;
}
/** Curved lines that wind around a square of dots. `n` cells a side (even, 4 to 12); the drawing is `size` wide. The same seed always gives the same kolam. */
export function kolam(seed: number, n = 6, style: KolamStyle = 'one', size = 1000): Kolam {
  n = Math.max(4, Math.min(12, Math.round(n / 2) * 2)); let all = linesOf(arcsOf(pattern(seed, n, style))); for (let i = 1; style === 'one' && all.length > 1 && i < 12; i++) { const other = linesOf(arcsOf(pattern(seed + i * 7919, n, style))); if (other.length < all.length) all = other; }
  const s = size * 0.92 / (n + 1), pad = (size - n * s) / 2, r = s / 2, rows = (n + 1) * n, f = (v: number) => v.toFixed(1);
  const xy = (p: number): [number, number] => (p < rows ? [p % n + 0.5, Math.floor(p / n)] : [(p - rows) % (n + 1), Math.floor((p - rows) / (n + 1)) + 0.5]);
  const lines: string[] = [], lens: number[] = [];
  for (const line of all) {
    const [x0, y0] = xy(line[0][1]); let d = `M${f(pad + x0 * s)} ${f(pad + y0 * s)}`, len = 0;
    for (const [arc, from] of line) {
      const [ax, ay] = xy(from), [bx, by] = xy(arc.a === from ? arc.b : arc.a); let cw: boolean;
      if (arc.turn === 1) { const mx = (ax + bx) / 2, my = (ay + by) / 2, ox = ax === bx ? (mx === 0 ? -1 : 1) : 0, oy = ax === bx ? 0 : my === 0 ? -1 : 1; cw = (ax - mx) * oy - (ay - my) * ox > 0; }      // round the outside of its dot
      else { const cx = Number.isInteger(ax) ? ax : bx, cy = Number.isInteger(ay) ? ay : by; cw = ((ax - cx) * (by - cy) - (ay - cy) * (bx - cx) > 0) === (arc.turn === 0.5); }
      d += `A${f(r)} ${f(r)} 0 ${arc.turn === 1.5 ? 1 : 0} ${cw ? 1 : 0} ${f(pad + bx * s)} ${f(pad + by * s)}`; len += r * Math.PI * arc.turn;
    }
    lines.push(d + 'Z'); lens.push(len);
  }
  const dots: [number, number][] = []; for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) dots.push([pad + j * s, pad + i * s]);
  return { size, dots, lines, lens };
}

// ---------------------------------------------------------------- beats (beatMaker)
export const TRACKS = ['drum', 'tabla', 'shaker', 'flute'] as const, STEPS = 8, RATE = 22050;
export type Beat = { bpm: number; grid: boolean[][] };
const row = (s: string) => [...s].map(c => c === '1'); const beat = (bpm: number, ...r: string[]): Beat => ({ bpm, grid: r.map(row) });
export const MOODS = { happy: beat(112, '10001010', '00100101', '10101010', '10010010'), calm: beat(78, '10000000', '00001000', '00100010', '10000100'), festival: beat(132, '10101010', '01010101', '11111111', '10100101') } as const;
export type BeatMood = keyof typeof MOODS;
export const copyBeat = (b: Beat): Beat => ({ bpm: b.bpm, grid: b.grid.map(r => [...r]) });
export const newBeat = (bpm: number, rnd: () => number = Math.random): Beat => { const g = [0.35, 0.3, 0.5, 0.3].map(p => Array.from({ length: STEPS }, () => rnd() < p)); g[0][0] = true; return { bpm, grid: g }; };
const NOTES = [0, 2, 4, 7, 9, 12, 9, 7].map(n => 392 * 2 ** (n / 12));      // five notes that fit together in any order
/** One round of the loop. A sound that rings past the end goes on at the start, so the loop has no click. */
export function renderBeat(b: Beat): Float32Array {
  const bpm = Math.max(60, Math.min(160, b.bpm)), per = Math.round(RATE * 30 / bpm), n = per * STEPS, out = new Float32Array(n), rnd = seeded(7), W = 2 * Math.PI / RATE;
  const put = (at: number, sec: number, f: (i: number) => number) => { const len = Math.min(n, Math.round(sec * RATE)); for (let i = 0; i < len; i++) out[(at + i) % n] += f(i) * Math.min(1, (len - i) / 200); };
  b.grid.forEach((r, k) => r.forEach((on, j) => { if (!on) return; const at = j * per; let ph = 0;
    if (k === 0) put(at, 0.34, i => { const t = i / RATE; ph += W * (50 + 95 * Math.exp(-t * 22)); return 0.85 * Math.sin(ph) * Math.exp(-t * 11); });
    else if (k === 1) put(at, 0.2, i => { const t = i / RATE; ph += W * (330 + 150 * Math.exp(-t * 30)); return 0.4 * (Math.sin(ph) + 0.35 * Math.sin(2.02 * ph)) * Math.exp(-t * 24); });
    else if (k === 2) { let was = 0; put(at, 0.07, i => { const x = rnd() * 2 - 1, y = x - was; was = x; return 0.16 * y * Math.exp(-(i / RATE) * 55); }); }
    else put(at, 0.42, i => { const t = i / RATE; ph += W * NOTES[j] * (1 + 0.004 * Math.sin(2 * Math.PI * 5.5 * t)); return 0.24 * (Math.sin(ph) + 0.18 * Math.sin(2 * ph)) * Math.min(1, t * 25) * Math.exp(-t * 5); }); }));
  let top = 0; for (const v of out) top = Math.max(top, Math.abs(v)); if (top > 0.95) for (let i = 0; i < n; i++) out[i] *= 0.95 / top; return out;
}
/** Sound numbers between -1 and 1 as a file every phone can play, `rounds` times over. */
export function wavOf(one: Float32Array, rounds = 1): Uint8Array {
  const n = one.length * rounds, u = new Uint8Array(44 + n * 2), v = new DataView(u.buffer); const word = (at: number, s: string) => { for (let i = 0; i < 4; i++) u[at + i] = s.charCodeAt(i); };
  word(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); word(8, 'WAVE'); word(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, RATE, true); v.setUint32(28, RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); word(36, 'data'); v.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.round(Math.max(-1, Math.min(1, one[i % one.length])) * 32767), true); return u;
}
/** The loop as a sound file. */
export const beatWav = (b: Beat, rounds = 4): Uint8Array => wavOf(renderBeat(b), rounds);
export const beatIsEmpty = (b: Beat) => !b.grid.some(r => r.some(Boolean));
