// Ad pictures (owner's yes 16 Dec 2026; server switches adPictures and adPictureVideo, OFF). Pure: where the photo, the words and the price go in each size.
// The picture is drawn on the phone from the person's own words. The same parts, drawn one by one, are what the server moves in the short video.
import { LOOKS, lookOf, type Look, type Op } from './designKinds';
import { words } from './photoLooks';

export type AdSize = 'story' | 'post' | 'square' | 'wide'; export type AdDesign = 'shelf' | 'bold' | 'inside' | 'full';
export type AdWords = { title: string; facts: string[]; price: string; unit: string; shop: string };
export type AdRead = AdWords & { note?: string };
/** w, h: what it is drawn in, the same as the video. px: the saved picture. */
export const SIZES: Record<AdSize, { w: number; h: number; px: number; name: string; use: string }> = {
  story: { w: 720, h: 1280, px: 1080, name: 'Story', use: '9:16' }, post: { w: 720, h: 900, px: 1080, name: 'Post', use: '4:5' },
  square: { w: 720, h: 720, px: 1080, name: 'Square', use: '1:1' }, wide: { w: 1280, h: 720, px: 1920, name: 'Wide', use: '16:9' } };
export const AD_SIZES = Object.keys(SIZES) as AdSize[];
export const AD_DESIGNS: { key: AdDesign; name: string }[] = [{ key: 'shelf', name: 'Clean' }, { key: 'bold', name: 'Bold' }, { key: 'inside', name: 'What is inside' }, { key: 'full', name: 'Photo behind' }];
export const PHOTO_LOOKS = [['plain', 'As taken'], ['warm', 'Warm'], ['bright', 'Bright'], ['evening', 'Evening light'], ['mono', 'Black and white'], ['dots', 'Comic dots']] as const;
export const EFFECTS = [['drop', 'Fall in'], ['turn', 'Turn'], ['zoom', 'Slow zoom'], ['open', 'Open up'], ['rise', 'Rise'], ['roll', 'Roll in'], ['pop', 'Pop'], ['page', 'Page turn']] as const;
export const SECONDS = [5, 6, 10, 15, 20, 30]; export const PHOTOS_MOST = 6; export { LOOKS };
export const pixels = (s: AdSize) => ({ width: SIZES[s].px, height: Math.round(SIZES[s].px * SIZES[s].h / SIZES[s].w) });

export const tidyWords = (w: AdWords): AdWords => { const t = (s: string, n: number) => (s ?? '').replace(/\s+/g, ' ').trim().slice(0, n); return { title: t(w.title, 60), facts: (w.facts ?? []).map(f => t(f, 60)).filter(Boolean).slice(0, 4), price: t(w.price, 24), unit: t(w.unit, 24), shop: t(w.shop, 40) }; };
/** The ad as plain words, to copy or to put in a post. */
export const asText = (x: AdWords) => { const w = tidyWords(x); return [w.title, w.facts.join(' · '), [w.price, w.unit].filter(Boolean).join(' '), w.shop].filter(Boolean).join('\n'); };
export const asLine = (x: AdWords) => asText(x).replace(/\n/g, ', ').slice(0, 80);
export const problem = (w: AdWords): string | null => (w.title.trim() ? null : 'Write what you sell first.');

export type AdParts = { base: Op[]; photo: Op[]; words: Op[]; price: Op[] };
/** Every part in its own list, drawn one on another in this order. Without a photo the words take its place; without a price there is none. */
export function adParts(size: AdSize, design: AdDesign, colour: string, raw: AdWords, hasPhoto: boolean, lift = 0): AdParts {
  const { w: W, h: H } = SIZES[size], L: Look = lookOf(colour), w = tidyWords(raw), wide = size === 'wide', full = design === 'full' && hasPhoto, bold = design === 'bold', inside = design === 'inside' && w.facts.length > 0;
  const M = wide ? 56 : 44, half = wide && !full && hasPhoto, tx = M, tw = half ? W * 0.5 - M * 1.4 : W - 2 * M, cx = tx + tw / 2;
  const ground = bold ? L.accent : L.bg, ink = full ? '#FFFFFF' : bold ? L.onAccent : L.ink, soft = full ? '#FFFFFF' : bold ? L.onAccent : L.soft;
  const base: Op[] = [{ t: 'rect', x: 0, y: 0, w: W, h: H, fill: ground }];
  // from the bottom up: the shop's name, the price, the facts; the photo gets what is left under the title
  const big = Math.round((wide ? 62 : size === 'story' ? 66 : size === 'square' ? 48 : 56) * (hasPhoto ? 1 : 1.2)), small = size === 'square' ? 28 : wide ? 30 : 32, gap = inside ? small * 1.5 : small * 1.25;
  const floor = (w.shop ? H - 84 : H - 34) - lift, priceY = floor - 84 - (size === 'story' ? 44 : 14), facts = w.facts.length ? (inside ? w.facts.length : 2) : 0, factsTop = (w.price ? priceY : floor) - 16 - facts * gap, under = factsTop + gap / 2;
  const top = big * 2.5 + (wide ? 40 : 34);
  const box = full ? { x: 0, y: 0, w: W, h: H } : half ? { x: W * 0.52, y: M, w: W * 0.48 - M, h: H - 2 * M } : { x: M * 1.6, y: top + 14, w: W - M * 3.2, h: factsTop - 26 - top };
  if (!full && hasPhoto) base.push(bold ? { t: 'rect', x: box.x - 14, y: box.y - 14, w: box.w + 28, h: box.h + 28, r: 36, fill: L.onAccent, opacity: 0.16 } : { t: 'circle', x: box.x + box.w / 2, y: box.y + box.h / 2, r: Math.min(box.w, box.h) * 0.52, fill: L.accent + '22' });
  if (!full && !bold) base.push({ t: 'rect', x: 0, y: 0, w: W, h: 14, fill: L.accent });
  const photo: Op[] = hasPhoto ? [{ t: 'photo', ...box, ...(full ? {} : { meet: true }) }] : [];
  const out: Op[] = []; if (full) out.push({ t: 'rect', x: 0, y: factsTop - big * 3, w: W, h: H - factsTop + big * 3, fill: '#000000', opacity: 0.55 });
  const titleMid = full ? factsTop - big * 1.45 : hasPhoto && !half ? 34 + big * 1.2 : Math.max(34 + big * 1.3, factsTop * 0.5);
  out.push(...words(w.title, cx, titleMid, big, tw, 2, { fill: ink, weight: '800' }));
  if (inside) w.facts.forEach((f, i) => { const y = under + i * gap; out.push({ t: 'circle', x: tx + 16, y: y - small * 0.05, r: 9, fill: full ? '#FFFFFF' : bold ? L.onAccent : L.accent }, ...words(f, tx + 42, y, small, tw - 42, 1, { fill: ink, anchor: 'start' })); });
  else if (w.facts.length) out.push(...words(w.facts.join(' · '), cx, under + gap / 2, small, tw, 2, { fill: soft }));
  if (w.shop) out.push(...words(w.shop, cx, H - 48 - lift, 28, tw, 1, { fill: ink, weight: '800' }));
  const price: Op[] = [];
  if (w.price) { const t = [w.price, w.unit].filter(Boolean).join(' '), pw = Math.min(tw, Math.max(170, Array.from(t).length * 27 + 64)), ph = 84, y = priceY;
    price.push({ t: 'rect', x: cx - pw / 2, y, w: pw, h: ph, r: 42, fill: bold ? L.onAccent : L.accent }, ...words(t, cx, y + ph / 2, 44, pw - 36, 1, { fill: bold ? L.accent : L.onAccent, weight: '800' })); }
  return { base, photo, words: out, price };
}
export const allOps = (p: AdParts): Op[] => [...p.base, ...p.photo, ...p.words, ...p.price];

/** Painted lines (parts of the width and height) to the round marks the server takes, at most 300 in all; size is a part of the longer side. */
export type Mark = { x: number; y: number; r: number }; export type Stroke = { points: number[]; size: number };
export function marksOf(l: Stroke[], most = 300): Mark[] {
  const all = l.flatMap(s => { const o: Mark[] = []; for (let i = 0; i + 1 < s.points.length; i += 2) o.push({ x: s.points[i], y: s.points[i + 1], r: s.size }); return o; });
  if (all.length <= most) return all; const k = all.length / most; return Array.from({ length: most }, (_, i) => all[Math.floor(i * k)]);
}
export const newDraftId = (now = Date.now(), rnd = Math.random()) => `ad-${now.toString(36)}-${Math.floor(rnd * 0xffffffff).toString(36).padStart(7, '0')}`;
export const factsOf = (s: string) => s.split(/[,\n]/).map(x => x.trim()).filter(Boolean).slice(0, 4);

/** The mark along the bottom, as the server puts it on the video: its picture is the sheet's second one. lift: the room the layout keeps for it. */
export type AdMark = { png: string; ratio: number; share: number; side: 'left' | 'center' | 'right' };
export const MARK_PAD = 16;
export function markBox(size: AdSize, m: AdMark) { const { w: W, h: H } = SIZES[size], w = Math.round(W * m.share), h = Math.round(w * m.ratio); return { x: m.side === 'left' ? MARK_PAD : m.side === 'center' ? (W - w) / 2 : W - w - MARK_PAD, y: H - h - MARK_PAD, w, h }; }
export const liftOf = (size: AdSize, m: AdMark | null) => (m ? markBox(size, m).h + 4 : 0);
export const markOp = (size: AdSize, m: AdMark | null): Op[] => (m ? [{ t: 'photo', n: 1, ...markBox(size, m), meet: true }] : []);
