// Touch first (simple LoopVib): move, resize, turn and delete what is on a photo with the fingers. Pure, tested in node. A layer moved by hand gets
// a `size` (R187: a part of the picture's width), so the preview, the post and the saved photo all place it with the one rule in placement.ts.
import { place } from './placement';
import { snap, snapTargets, type EdLayer } from './layerDoc';
export type Box = { w: number; h: number };                       // a layer's natural size in pixels, before scaling
export const MIN_SCALE = 0.3, MAX_SCALE = 4, REACH = 44;          // the server's limits; no target smaller than a fingertip
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v)); const r4 = (n: number) => Math.round(n * 1e4) / 1e4;
export const movable = (l: EdLayer | undefined): boolean => !!l && (l.kind === 'text' || l.kind === 'emoji' || l.kind === 'moji' || l.kind === 'art') && !l.hidden;
/** As wide as it is drawn now, never wider than the picture. One without a size hangs from its top (upper half) or stands on its bottom: `shift` keeps it where it is seen. */
export function sized(l: EdLayer, natural: Box, W: number, H: number, shift = true): EdLayer {
  if (l.size) return l; const half = shift ? (natural.h * (l.scale ?? 1)) / 2 / Math.max(1, H) : 0, y = l.y ?? 0.5;
  return { ...l, size: r4(clamp(natural.w / Math.max(1, W), 0.02, 0.95)), y: r4(clamp(y > 0.5 ? y - half : y + half, 0, 1)) };
}
/** The finger moved by dx, dy. The centre snaps to the middle and the safe lines; `on` says which lines to draw. Saved as a centre, never as an anchor. */
export function moved(l: EdLayer, dx: number, dy: number, W: number, H: number, aspect: number): { l: EdLayer; on: { x: number | null; y: number | null } } {
  const p = place(l, W, H, aspect), s = snap({ x: p.cx + dx, y: p.cy + dy }, snapTargets(W, H, p.w, p.h));
  const x = clamp((s.x ?? p.cx + dx) / W, 0, 1), y = clamp((s.y ?? p.cy + dy) / H, 0, 1);
  return { l: { ...l, anchor: undefined, x: r4(x), y: r4(y) }, on: { x: s.x, y: s.y } };
}
type P = { pageX: number; pageY: number };
export const spread = (t: readonly P[]) => ({ d: Math.hypot(t[1].pageX - t[0].pageX, t[1].pageY - t[0].pageY), a: (Math.atan2(t[1].pageY - t[0].pageY, t[1].pageX - t[0].pageX) * 180) / Math.PI, x: (t[0].pageX + t[1].pageX) / 2, y: (t[0].pageY + t[1].pageY) / 2 });
/** -180..180, as the server takes it; within 4 degrees of straight it is straight. */
export const turn = (deg: number): number => { let r = ((((deg + 180) % 360) + 360) % 360) - 180; for (const q of [-180, -90, 0, 90, 180]) if (Math.abs(r - q) <= 4) r = q; return Math.round(r * 10) / 10; };
export const twisted = (l: EdLayer, from: { d: number; a: number }, to: { d: number; a: number }): EdLayer => ({ ...l, scale: Math.round(clamp((l.scale ?? 1) * (to.d / Math.max(1, from.d)), MIN_SCALE, MAX_SCALE) * 100) / 100, rot: turn((l.rot ?? 0) + to.a - from.a) });
/** What is under the finger: the top one first; small ones are as big as a fingertip. A locked one can't be taken. */
export function hit(list: EdLayer[], at: { x: number; y: number }, W: number, H: number, naturals: Record<string, Box | undefined>, locked: string[] = []): number {
  for (let i = list.length - 1; i >= 0; i--) {
    const l = list[i], n = naturals[String(l.id)]; if (!movable(l) || !n || locked.includes(String(l.id))) continue;
    const p = place(sized(l, n, W, H), W, H, n.h / Math.max(1, n.w)), t = (-p.rot * Math.PI) / 180, dx = at.x - p.cx, dy = at.y - p.cy;
    if (Math.abs(dx * Math.cos(t) - dy * Math.sin(t)) <= Math.max(REACH, p.w) / 2 && Math.abs(dx * Math.sin(t) + dy * Math.cos(t)) <= Math.max(REACH, p.h) / 2) return i;
  }
  return -1;
}
/** Text never runs off the picture: made smaller until it fits (as it is turned), then its centre moves in. Other kinds may hang over the edge. */
export function fitted(l: EdLayer, W: number, H: number, aspect: number): EdLayer {
  if (l.kind !== 'text' || !l.size) return l;
  const wide = (q: EdLayer) => { const p = place(q, W, H, aspect), t = (p.rot * Math.PI) / 180, c = Math.abs(Math.cos(t)), s = Math.abs(Math.sin(t)); return { p, w: p.w * c + p.h * s, h: p.w * s + p.h * c }; };
  const a = wide(l), k = Math.min(1, (0.96 * W) / Math.max(1, a.w), (0.96 * H) / Math.max(1, a.h)); const fit = k < 1 ? { ...l, scale: Math.max(MIN_SCALE, Math.floor((l.scale ?? 1) * k * 100) / 100) } : l;
  const b = k < 1 ? wide(fit) : a, in1 = (v: number, half: number, all: number) => clamp(v, Math.min(half, all / 2), Math.max(all - half, all / 2)); const x = in1(b.p.cx, b.w / 2, W), y = in1(b.p.cy, b.h / 2, H);
  return Math.abs(x - b.p.cx) < 0.5 && Math.abs(y - b.p.cy) < 0.5 ? fit : { ...fit, anchor: undefined, x: r4(x / W), y: r4(y / H) };
}
/** The layer with its size once its words are measured (`n` is the size of `value`), or null when there is nothing to do. `sizedAs` (never posted) says which
 *  words the size belongs to; it is kept on the layer, so other words are measured again also after the page was drawn anew. The letters stay as big as they were. */
export function measured(l: EdLayer, n: Box | undefined, value: string | undefined, W: number, H: number, shift = true): EdLayer | null {
  if (!movable(l) || !n || value !== l.value) return null; const as = (l as { sizedAs?: string }).sizedAs;
  if (l.size && (l.kind !== 'text' || as === undefined || as === l.value)) return null;
  return { ...fitted(sized({ ...l, size: undefined }, n, W, H, shift && !l.size), W, H, n.h / Math.max(1, n.w)), sizedAs: l.value } as EdLayer;
}
/** Other words on a text: what it was measured with is remembered, so its size follows. */
export const reworded = (l: EdLayer, value: string): EdLayer => ({ ...l, value, ...(l.size ? { sizedAs: (l as { sizedAs?: string }).sizedAs ?? l.value } : {}) } as EdLayer);
/** A new text shows a hint until something is typed. The unseen mark at its end tells it from real words; a hint is never posted or kept in a draft. */
export const HINT = '\u200B';
export const isHint = (l: { kind: string; value: string } | undefined): boolean => !!l && l.kind === 'text' && l.value.endsWith(HINT);
/** The bin stands in the photo's bottom edge; a low, wide photo has no room for that, so there it stands under the photo. */
export const BIN = 64;
export const binTop = (H: number): number => (H < 320 ? H + 8 : H - BIN - 12);
export const overBin = (at: { x: number; y: number }, W: number, H: number): boolean => Math.abs(at.x - W / 2) <= BIN / 2 + 8 && at.y >= binTop(H) - (H < 320 ? 0 : 8);
/** The frame the fingers work in has the photo's own shape, so what is seen is what is saved; a tall one gets narrower instead of being cut. */
export function frame(ratio: number | null | undefined, avail: number, most = 520): Box {
  const r = ratio && Number.isFinite(ratio) && ratio > 0 ? clamp(ratio, 0.4, 2.5) : 0.8; const w = Math.min(avail, most * r); return { w: Math.round(w), h: Math.round(w / r) };
}
/** Reorder by dragging: where item `from` lands after moving dy, given each item's height. */
export function dropAt(from: number, dy: number, heights: number[]): number {
  let to = from, left = Math.abs(dy); const step = dy > 0 ? 1 : -1;
  while (heights[to + step] != null && left > heights[to + step] / 2) { left -= heights[to + step]; to += step; } return to;
}
export const reordered = <X,>(xs: X[], from: number, to: number): X[] => { const n = [...xs]; const [m] = n.splice(from, 1); n.splice(to, 0, m); return n; };

/** CALLS_15DEC #12: words and stickers put on a chat photo by hand, as /media/markup takes them. Words still showing the hint are left out. */
const KEEP = ['kind', 'value', 'x', 'y', 'scale', 'rot', 'size', 'color', 'outline', 'align', 'opacity', 'flipX', 'flipY'] as const;
export const toLayers = (list: { kind: string; value: string }[]): Record<string, unknown>[] => list.filter(l => !isHint(l) && (l.kind === 'text' ? l.value.trim() : true))
  .map(l => Object.fromEntries(KEEP.filter(k => (l as any)[k] != null).map(k => [k, (l as any)[k]])));

/** CALLS_15DEC #24: where an item lands in a row after it is dragged dx pixels; step = one item's width plus the gap. */
export const slotAfterDrag = (from: number, dx: number, step: number, count: number): number => Math.max(0, Math.min(count - 1, from + Math.round(dx / Math.max(1, step))));
