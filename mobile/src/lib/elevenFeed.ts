// How each of the eleven designs groups the Drops on Glow's first page. Pure, so it can be tested (test/elevenFeed.test.ts).
import type { Eleven } from '../theme/eleven';

/** How many Drops stand together, repeating. */
export const PATTERN: Record<Eleven, readonly number[]> = {
  still: [1], frontrow: [1], monsoon: [1], orbit: [1, 2], sunday: [1, 1, 1, 2], sticker: [1, 2], raga: [1, 6], intheloop: [8], yours: [3, 2], boardroom: [1], atrium: [1],
};
type P = { id: string; kind?: string; mediaUrl?: string | null; media?: { url: string; kind: string }[]; mediaKind?: string | null; edit?: any; canvas?: any; poll?: any; boosted?: boolean; sound?: any };
/** Drops with something to press, hear or read inside them (polls, questions, links, shops, duets, layouts of several photos) keep the full card, so nothing is lost. */
export const needsCard = (p: P): boolean => !!p.poll || !!p.boosted || ['question', 'link', 'audio'].includes(p.kind ?? '') || !!p.edit?.duetOf || !!p.canvas?.audio || !!p.canvas?.caption
  || !!p.canvas?.products?.length || !!p.canvas?.stickers?.length || !!p.canvas?.drawing?.length || p.canvas?.dual === true;

export type Block<T> = { at: number; step: number; card: boolean; posts: T[]; catchUp: boolean; promo: boolean; ad: boolean };
/** Groups the Drops that are shown. The catch-up line comes before the first Drop already seen; the two paid places follow the first and the third Drop, after a whole group. */
export function blocksOf<T extends P>(d: Eleven, posts: T[], cuId: string | null, gone: (p: T) => boolean): Block<T>[] {
  const pat = PATTERN[d]; const out: Block<T>[] = []; let cur: Block<T> | null = null; let step = 0; let n = 0; let cut = false;
  let wait: T[] = [];   // full cards met inside a group stand after it, so a shelf, a deck or a board is never cut short
  const card1 = (p: T) => { out.push({ at: 0, step: -1, card: true, posts: [p], catchUp: cut, promo: false, ad: false }); cut = false; };
  const shut = () => { if (cur) { out.push(cur); cur = null; } for (const p of wait) card1(p); wait = []; };
  for (const p of posts) {
    if (p.id === cuId) { shut(); cut = true; }
    if (gone(p)) continue;
    const card = d !== 'boardroom' && needsCard(p);
    if (card) { if (cur) wait.push(p); else card1(p); continue; }
    const b: Block<T> = cur ?? { at: 0, step: step++ % pat.length, card: false, posts: [], catchUp: cut, promo: false, ad: false };
    cut = false; b.posts.push(p); cur = b;
    if (b.posts.length >= pat[b.step]) shut();
  }
  shut();
  for (const b of out) { b.at = n; n += b.posts.length; }
  const after = (k: number) => out.find(b => b.at + b.posts.length >= k) ?? out[out.length - 1];
  if (n) after(1).promo = true;
  if (n > 2) after(3).ad = true;
  return out;
}
/** Black or white, whichever reads better on the colour. */
export function inkOn(hex: string): '#FFFFFF' | '#0B1020' {
  const v = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(x => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  const l = 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  return 1.05 / (l + 0.05) >= (l + 0.05) / 0.056 ? '#FFFFFF' : '#0B1020';
}
