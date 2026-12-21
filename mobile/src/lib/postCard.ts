// Post cards (owner, 17 Dec 2026; server switch postCards, OFF): one post, or new words and up to 4 pictures, as a full picture for a story, in 9 looks.
// Pure: gives the draw steps for DesignSheet. Names, handles and marks come from the server (GET /sparks/cards); nothing here is typed by the person but `words`.
// A story is 9:16 and a taller phone cuts its sides, and the story page has its own buttons at the top and the bottom: what is said stays inside X and TOP-BOTTOM.
import type { Op } from './designKinds';
import { cardLines } from './cardLines';

export const CARD = { w: 400, h: 711 }; export const CARD_PX = { width: 1080, height: 1920 }; export const CARD_WORDS = 280; export const CARD_PICS = 4;
const X = 46, W = CARD.w - 2 * X, TOP = 118, BOTTOM = 500;      // under 500 the story page has its own buttons (comment, save, reposts)
export type CardLook = 'clean' | 'dark' | 'glass' | 'quote' | 'photo' | 'side' | 'chat' | 'then' | 'words';
export const CARD_LOOKS: CardLook[] = ['clean', 'dark', 'glass', 'quote', 'photo', 'side', 'chat', 'then', 'words'];
/** photo, pics: which picture of the sheet (its place in the list given to DesignSheet). */
export type Who = { name: string; handle: string; mark: boolean; photo?: number };
export type CardIn = { who: Who; words: string; pics: number[]; date?: string; quote?: { who: Who; words: string; date: string; pic?: number } | null; before: string; now: string; /** how the words on the photo are drawn */ style?: WordStyle };
/** The text styles of a story (lib/layers) that stay easy to read over a photo. */
export const WORD_STYLES = ['shadow', 'glow', 'label', 'stacked'] as const; export type WordStyle = (typeof WORD_STYLES)[number];
const SUITS: Record<string, WordStyle> = { noir: 'stacked', vivid: 'label', cool: 'glow', dream: 'glow', sketch: 'label', pop: 'stacked', neon: 'glow', duotone: 'stacked', comic: 'label', oil: 'label', pixel: 'stacked', ghost: 'stacked', frost: 'glow' };
/** The style we suggest for a filter; the person can take another. Quiet filters, and a new one nobody chose for yet: the plain shadow. */
export const styleFor = (filter: string | null): WordStyle => (filter && SUITS[filter]) || 'shadow';
/** "Before and now" needs a post from before; "Photo first" and "Words on the photo" need a picture. */
export const looksFor = (c: Pick<CardIn, 'pics' | 'quote'>): CardLook[] => CARD_LOOKS.filter(l => (l === 'then' ? !!c.quote : l === 'photo' || l === 'words' ? c.pics.length > 0 : true));

type Ink = { ink: string; soft: string; box: string; line: string; boxOpacity?: number; accent: string };
const LIGHT: Ink = { ink: '#0E1838', soft: '#5B6480', box: '#F4F6FC', line: '#DCE2F0', accent: '#2F6BFF' };
const DARK: Ink = { ink: '#FFFFFF', soft: '#C9CEE0', box: '#1B274D', line: '#34426F', accent: '#8FB4FF' };
const GLASS: Ink = { ink: '#0E1838', soft: '#3F4868', box: '#FFFFFF', line: '#FFFFFF', boxOpacity: 0.55, accent: '#2F6BFF' };
const wide = (t: string) => (/[^\u0000-ɏ -⁯₹]/.test(t) ? 0.74 : 0.56);      // how wide a letter is for its size: Indian letters are wider
const fit = (t: string, w: number, size: number, max: number) => cardLines(t, Math.max(4, Math.floor(w / (size * wide(t)))), max);
const at = (h: string) => `@${h.replace(/^@/, '')}`;      // the server keeps it with its @
type Block = { h: number; draw: (x: number, y: number) => Op[] };

/** Words as large as their room allows. */
function words(t: string, w: number, room: number, I: Ink, sizes = [32, 27, 23, 19, 16, 14], weight: '400' | '700' | '800' = '700'): Block {
  if (!t.trim()) return { h: 0, draw: () => [] };
  let size = sizes[sizes.length - 1];
  for (const s of sizes) { const n = fit(t, w, s, 99).length; if (n * s * 1.3 <= room && n <= (s >= 27 ? 4 : s >= 23 ? 6 : 99)) { size = s; break; } }
  const lh = size * 1.3, ls = fit(t, w, size, Math.max(1, Math.floor(room / lh)));
  return { h: ls.length * lh, draw: (x, y) => ls.map((l, i): Op => ({ t: 'text', x, y: y + size + i * lh, size, weight, fill: I.ink, text: l })) };
}
function face(who: Who, x: number, y: number, d: number, I: Ink): Op[] {
  if (who.photo !== undefined) return [{ t: 'photo', x, y, w: d, h: d, r: d / 2, n: who.photo }];
  return [{ t: 'circle', x: x + d / 2, y: y + d / 2, r: d / 2, fill: I.accent }, { t: 'text', x: x + d / 2, y: y + d * 0.65, size: d * 0.42, weight: '700', anchor: 'middle', fill: I === DARK ? '#0E1838' : '#FFFFFF', text: Array.from(who.name.trim() || who.handle)[0] ?? '' }];
}
const widthOf = (t: string, size: number) => Array.from(t).length * size * wide(t);
function markAt(x: number, y: number, s: number): Op[] {      // the mark of a checked account, drawn, only when the server says so
  return [{ t: 'circle', x: x + s / 2, y: y + s / 2, r: s / 2, fill: '#2F6BFF' }, { t: 'path', d: `M${x + s * 0.28} ${y + s * 0.52}l${s * 0.17} ${s * 0.17} ${s * 0.29} ${-s * 0.34}`, stroke: '#FFFFFF', sw: s * 0.13 }];
}
function head(who: Who, I: Ink, sub?: string): Block {
  return { h: 44, draw: (x, y) => { const name = fit(who.name, 148, 16, 1)[0] ?? ''; return [...face(who, x, y, 44, I),
    { t: 'text', x: x + 54, y: y + 18, size: 16, weight: '800', fill: I.ink, text: name }, ...(who.mark ? markAt(x + 58 + widthOf(name, 16), y + 5, 15) : []),
    { t: 'text', x: x + 54, y: y + 37, size: 12.5, fill: I.soft, text: fit(`${at(who.handle)}${sub ? ` · ${sub}` : ''}`, 190, 12.5, 1)[0] ?? '' }]; } };
}
const brand = (I: Ink, y: number): Op[] => [{ t: 'brand', x: X + W - 82, y: y + 1, size: 22 }, { t: 'text', x: X + W, y: y + 17, size: 14, weight: '800', anchor: 'end', fill: I.ink, text: 'LoopVib' }];
function pictures(p: number[], w: number, h: number): Block {
  const g = 8, r = 16, a = (w - g) / 2, b = (h - g) / 2; const pic = (n: number, x: number, y: number, ww: number, hh: number): Op => ({ t: 'photo', x, y, w: ww, h: hh, r, n });
  if (!p.length) return { h: 0, draw: () => [] };
  return { h, draw: (x, y) => p.length === 1 ? [pic(p[0], x, y, w, h)] : p.length === 2 ? [pic(p[0], x, y, a, h), pic(p[1], x + a + g, y, a, h)]
    : p.length === 3 ? [pic(p[0], x, y, a, h), pic(p[1], x + a + g, y, a, b), pic(p[2], x + a + g, y + b + g, a, b)] : p.slice(0, 4).map((n, i) => pic(n, x + (i % 2) * (a + g), y + (i > 1 ? b + g : 0), a, b)) };
}
function quoteBox(q: NonNullable<CardIn['quote']>, w: number, I: Ink, lines = 3): Block {
  const tw = w - 28 - (q.pic !== undefined ? 64 : 0); const ls = q.words.trim() ? fit(q.words, tw, 13.5, lines) : []; const h = Math.max(48 + ls.length * 18 + (ls.length ? 10 : 2), q.pic !== undefined ? 84 : 0);
  const name = fit(q.who.name, tw - 46, 13.5, 1)[0] ?? '';
  return { h, draw: (x, y) => [{ t: 'rect', x, y, w, h, r: 16, fill: I.line, opacity: I.boxOpacity }, { t: 'rect', x: x + 1.2, y: y + 1.2, w: w - 2.4, h: h - 2.4, r: 15, fill: I.box, opacity: I.boxOpacity },
    ...face(q.who, x + 14, y + 12, 26, I), { t: 'text', x: x + 47, y: y + 23, size: 13.5, weight: '700', fill: I.ink, text: name }, ...(q.who.mark ? markAt(x + 50 + widthOf(name, 13.5), y + 12, 12) : []),
    { t: 'text', x: x + 47, y: y + 38, size: 11, fill: I.soft, text: fit(`${at(q.who.handle)} · ${q.date}`, tw - 33, 11, 1)[0] ?? '' },
    ...ls.map((l, i): Op => ({ t: 'text', x: x + 14, y: y + 61 + i * 18, size: 13.5, fill: I.ink, text: l })), ...(q.pic !== undefined ? [{ t: 'photo', x: x + w - 70, y: y + 14, w: 56, h: 56, r: 10, n: q.pic } as Op] : [])] };
}
const label = (t: string, I: Ink): Block => ({ h: 22, draw: (x, y) => [{ t: 'text', x, y: y + 14, size: 12.5, weight: '800', fill: I.accent, text: t }] });
/** One under the other, in the middle of the room there is. */
function stack(bs: Block[], x: number, gap = 16, top = TOP, bottom = BOTTOM): Op[] {
  const on = bs.filter(b => b.h > 0); const h = on.reduce((a, b) => a + b.h, 0) + gap * Math.max(0, on.length - 1); let y = top + Math.max(0, (bottom - top - h) / 2); const out: Op[] = [];
  for (const b of on) { out.push(...b.draw(x, y)); y += b.h + gap; } return out;
}
const room = (...used: number[]) => BOTTOM - TOP - used.reduce((a, b) => a + (b ? b + 16 : 0), 0);
const page = (fill: string): Op => ({ t: 'rect', x: 0, y: 0, w: CARD.w, h: CARD.h, fill });
const picsH = (n: number, quoted: boolean) => (!n ? 0 : n > 2 ? (quoted ? 140 : 200) : quoted ? 125 : 185);

export function cardOps(look: CardLook, c: CardIn): Op[] {
  const I = look === 'dark' || look === 'photo' || look === 'words' || look === 'quote' ? DARK : look === 'glass' ? GLASS : LIGHT; const q = c.quote ?? null;
  const H = head(c.who, I, c.date);
  if (look === 'quote') {      // the words alone, as large as they go
    const Q = q ? quoteBox(q, W, I, c.pics.length ? 1 : 2) : null, P = pictures(c.pics, W, c.pics.length ? (Q ? 70 : 120) : 0); const T = words(c.words || q?.words || '', W, room(44, 34, P.h, Q?.h ?? 0) - 42, I, [42, 36, 31, 27, 23, 19, 16], '800');
    const mark: Block = { h: 34, draw: (x, y) => [{ t: 'path', d: `M${x} ${y + 34}V${y + 18}Q${x} ${y + 2} ${x + 16} ${y}v8q-7 2 -7 10h8v16zM${x + 25} ${y + 34}V${y + 18}Q${x + 25} ${y + 2} ${x + 41} ${y}v8q-7 2 -7 10h8v16z`, fill: '#8FB4FF' }] };
    return [page('#3B2FB8'), { t: 'circle', x: 380, y: 60, r: 170, fill: '#4F63FF' }, { t: 'circle', x: 20, y: 680, r: 190, fill: '#5A3FD6' }, ...stack([mark, T, P, ...(Q ? [Q] : []), H], X, 18, TOP + 34), ...brand(I, TOP - 6)];
  }
  if (look === 'photo') {      // the first picture is the page
    const rest = pictures(c.pics.slice(1), W, c.pics.length > 1 ? 70 : 0), Q = q ? quoteBox(q, W, I, 1) : null; const T = words(c.words, W, room(44, rest.h, Q?.h ?? 0) - 30, I, [29, 25, 22, 19, 16]);
    const h = [H, T, rest, Q].reduce((a, b) => a + (b?.h ? b.h + 14 : 0), 0);
    return [page('#0E1838'), { t: 'photo', x: 0, y: 0, w: CARD.w, h: CARD.h, n: c.pics[0] }, { t: 'rect', x: 0, y: 0, w: CARD.w, h: CARD.h, fill: '#0E1838', opacity: 0.22 }, ...[0, 1, 2, 3].map((i): Op => ({ t: 'rect', x: 0, y: BOTTOM - h - 40 + i * 16, w: CARD.w, h: CARD.h, fill: '#0E1838', opacity: 0.24 })),
      ...stack([H, T, rest, ...(Q ? [Q] : [])], X, 14, BOTTOM - h + 14, BOTTOM), { t: 'rect', x: X + W - 92, y: TOP - 14, w: 102, h: 38, r: 19, fill: '#0E1838', opacity: 0.55 }, ...brand(I, TOP - 7)];
  }
  if (look === 'words') {      // the whole photo, its words on a soft dark band; only the picture has the filter
    const rest = pictures(c.pics.slice(1), W, c.pics.length > 1 ? 84 : 0), Q = q ? quoteBox(q, W, I, 2) : null; const T = words(c.words, W - 12, Math.min(250, room(44, rest.h, Q?.h ?? 0) - 60), I, [36, 31, 27, 23, 19, 16, 14], '800');
    const all = [T, rest, Q, H], h = all.reduce((a, b) => a + (b?.h ? b.h + 16 : 0), -16), top = BOTTOM - h;
    const styled: Block = { h: T.h, draw: (x, y) => { const ls = T.draw(x + 6, y) as Extract<Op, { t: 'text' }>[]; const st = c.style ?? 'shadow'; return ls.flatMap((l): Op[] => { const d = l.size / 14;
      if (st === 'label') return [{ t: 'rect', x: l.x - 7, y: l.y - l.size * 0.98, w: Math.min(W + 2, widthOf(l.text, l.size) * 1.04 + 14), h: l.size * 1.28, r: l.size / 5, fill: '#FFFFFF' }, { ...l, fill: '#0E1838' }];
      if (st === 'stacked') return [{ ...l, y: l.y + 2 * d, fill: '#FFD24A' }, { ...l, y: l.y + d, fill: '#E4572E' }, l];
      if (st === 'glow') return [{ ...l, stroke: '#8FB4FF', sw: d * 4, opacity: 0.22 }, { ...l, stroke: '#8FB4FF', sw: d * 2, opacity: 0.4 }, l];
      return [{ ...l, x: l.x + d * 0.6, y: l.y + d * 0.9, fill: '#000000', opacity: 0.55 }, l]; }); } };
    return [page('#0E1838'), { t: 'photo', x: 0, y: 0, w: CARD.w, h: CARD.h, n: c.pics[0] }, ...Array.from({ length: 12 }, (_, i): Op => ({ t: 'rect', x: 0, y: top - 84 + i * 8, w: CARD.w, h: CARD.h, fill: '#0E1838', opacity: 0.085 })),
      ...stack([styled, rest, ...(Q ? [Q] : []), H], X, 16, top, BOTTOM), { t: 'rect', x: X + W - 92, y: TOP - 14, w: 102, h: 38, r: 19, fill: '#0E1838', opacity: 0.55 }, ...brand(I, TOP - 7)];
  }
  if (look === 'side') {      // words on the left, pictures one under the other on the right
    const n = Math.min(c.pics.length, 4), Q = q ? quoteBox(q, W, I, 2) : null; const high = room(44, Q?.h ?? 0), lw = n ? 148 : W, ph = n ? Math.min(high, n === 1 ? 250 : 320) : 0; const T = words(c.words, lw, high, I, [27, 23, 20, 17, 15, 13]); const one = n ? (ph - 8 * (n - 1)) / n : 0;
    const both: Block = { h: Math.max(T.h, ph), draw: (x, y) => [...T.draw(x, y + Math.max(0, (Math.max(T.h, ph) - T.h) / 2)), ...c.pics.slice(0, n).map((p, i): Op => ({ t: 'photo', x: x + lw + 12, y: y + i * (one + 8), w: W - lw - 12, h: one, r: 14, n: p }))] };
    return [page('#EEF2FF'), ...(n ? [{ t: 'rect', x: X + lw + 60, y: 0, w: 200, h: CARD.h, fill: '#DDE5FF' } as Op] : []), ...stack([H, both, ...(Q ? [Q] : [])], X), ...brand(I, stackTop([H, both, Q]) + 2)];
  }
  if (look === 'chat') {      // said in a chat: the post from before, then the answer
    const bw = W - 34; const A: Ink = { ...LIGHT, ink: '#FFFFFF' }; const Q = q ? quoteBox(q, bw, LIGHT, 3) : null, P = pictures(c.pics, bw, picsH(c.pics.length, !!q) * 0.85); const T = words(c.words, bw - 32, room(44, P.h, Q?.h ?? 0) - 28, A, [24, 21, 18, 16, 14]);
    const bubble: Block = T.h ? { h: T.h + 26, draw: (x, y) => [{ t: 'rect', x: x + 34, y, w: bw, h: T.h + 26, r: 20, fill: '#2F6BFF' }, { t: 'path', d: `M${x + W - 20} ${y + T.h + 8}q4 14 16 20q-18 1 -30 -6z`, fill: '#2F6BFF' }, ...T.draw(x + 50, y + 11)] } : { h: 0, draw: () => [] };
    const pic: Block = { h: P.h, draw: (x, y) => P.draw(x + 34, y) };
    return [page('#E6ECFB'), ...stack([H, ...(Q ? [Q] : []), bubble, pic], X), ...brand(I, stackTop([H, Q, bubble, pic]) + 2)];
  }
  if (look === 'then' && q) {
    const b = quoteBox(q, W, I, c.pics.length ? 1 : 4), P = pictures(c.pics, W, c.pics.length ? (c.pics.length > 2 ? 100 : 86) : 0); const T = words(c.words, W, room(44, 22, 22, b.h, P.h), I);
    const all = [H, label(c.before, I), b, label(c.now, I), T, P]; return [page('#FFFFFF'), { t: 'rect', x: X - 18, y: 0, w: 4, h: CARD.h, fill: '#DCE2F0' }, ...stack(all, X, 13), ...brand(I, stackTop(all, 13) + 2)];
  }
  const inner = look === 'glass' ? 16 : 0; const w = W - 2 * inner;      // clean, dark, glass
  const P = pictures(c.pics, w, picsH(c.pics.length, !!q)), Q = q ? quoteBox(q, w, I) : null; const T = words(c.words, w, room(44, P.h, Q?.h ?? 0) - 2 * inner, I);
  const all = [H, T, P, Q], top = stackTop(all), x = X + inner;
  const back: Op[] = look === 'dark' ? [page('#0E1838')] : look === 'clean' ? [page('#FFFFFF')]
    : [page('#4F63FF'), { t: 'circle', x: 350, y: 120, r: 190, fill: '#8B6BFF' }, { t: 'circle', x: 30, y: 590, r: 210, fill: '#38A3FF' }, { t: 'circle', x: 370, y: 640, r: 120, fill: '#FF8FB8' },
      { t: 'rect', x: X - 6, y: top - 22, w: W + 12, h: 2 * (355.5 - 10.5 - top) + 44, r: 28, fill: '#FFFFFF', opacity: 0.74 }];
  const logo = brand(I, top + 2).map(o => ({ ...o, x: (o as { x: number }).x - inner }) as Op);
  return [...back, ...stack([H, T, P, ...(Q ? [Q] : [])], x), ...logo];
}
function stackTop(bs: (Block | null)[], gap = 16): number { const on = bs.filter((b): b is Block => !!b && b.h > 0); const h = on.reduce((a, b) => a + b.h, 0) + gap * Math.max(0, on.length - 1); return TOP + Math.max(0, (BOTTOM - TOP - h) / 2); }
