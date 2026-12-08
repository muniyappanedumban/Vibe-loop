// R187 the photo editor's layer document (for the editor screens, tab vibeloop6): undo/redo, order, bounds for handles and snap
// guides, the export's answer in words, and the "not available" state. Pure. Positions come only from lib/placement.ts, the rule the
// server's export burns with (golden-tested on the exported pixels), so what the handles show is what the saved photo gets.
import { place, ANCHORS, MARGIN, type Placeable } from './placement';

export type EdLayer = Placeable & { kind: string; value: string; src?: string; color?: string; photo?: number; [k: string]: unknown };
export type LHist = { past: EdLayer[][]; now: EdLayer[]; future: EdLayer[][]; live?: boolean; start?: EdLayer[] };   // live: a drag/pinch in progress (lBegin…lEnd)
export const LHISTORY = 50;
/** Stable layer id (R187, for lock/selection/reorder): made with the layer, kept through edits, undo/redo and reorder, new on
 *  duplicate; a list without ids (old drafts, editors) gets them on the way in. App-only: layerBody never sends it. */
let seq = 0;
export const newLayerId = () => `l${Date.now().toString(36)}${(seq++).toString(36)}${Math.random().toString(36).slice(2, 6)}`;
const hasId = (l: EdLayer) => typeof l.id === 'string' && !!l.id;
/** A layer without an id takes the id of the layer at its place in `prev` (an editor that rebuilt the list), if that id is free; else a new one.
 *  Editors MUST keep `id` (spread the layer: {...l, ...change}); the position fallback is only for old drafts, and after a removal or
 *  reorder it would hand a lock or selection to the wrong layer. */
export const withIds = (list: EdLayer[], prev: EdLayer[] = []): EdLayer[] => {
  if (list.every(hasId)) return list;
  const used = new Set(list.filter(hasId).map(l => l.id));
  return list.map((l, i) => { if (hasId(l)) return l; const p = prev[i]?.id; const id = typeof p === 'string' && p && !used.has(p) ? p : newLayerId(); used.add(id); return { ...l, id }; });
};

export const lNew = (layers: EdLayer[] = []): LHist => ({ past: [], now: withIds(layers), future: [] });
const step = (h: LHist, now: EdLayer[]): LHist => (now === h.now ? h : { past: [...h.past, h.now].slice(-LHISTORY), now, future: [] });
export const lUndo = (g: LHist): LHist => { const h = lEnd(g); return (h.past.length ? { past: h.past.slice(0, -1), now: h.past[h.past.length - 1], future: [h.now, ...h.future] } : h); };   // Undo mid-gesture closes the gesture first
export const lRedo = (g: LHist): LHist => { const h = lEnd(g); return (h.future.length ? { past: [...h.past, h.now], now: h.future[0], future: h.future.slice(1) } : h); };
export const canUndo = (h: LHist) => h.past.length > 0;
export const canRedo = (h: LHist) => h.future.length > 0;

/** Same layers, compared by value (a recolour that changes nothing, an editor that rebuilds the list). */
export const sameList = (a: EdLayer[], b: EdLayer[]) => a === b || (a.length === b.length && a.every((x, i) => JSON.stringify(x) === JSON.stringify(b[i])));
/** A whole new list from an editor (LayerEditor, MagicPick, a style change) as one undo step; an equal list (by value) is no step. */
export const lSet = (h: LHist, raw: EdLayer[]) => { const list = withIds(raw, h.now); return (sameList(h.now, list) ? h : h.live ? { ...h, now: list } : step(h, list)); };
/** One undo step per gesture (bg vibeloop4/vibeloop1). lBegin only remembers where the gesture started: past, future and the cap
 *  are untouched, so a touch that changes nothing changes nothing (Redo kept, oldest step kept). lLive moves the list each frame.
 *  lEnd records ONE step from the start list, and only when the result differs (by value). */
export const lBegin = (h: LHist): LHist => (h.live ? h : { ...h, live: true, start: h.now });
export const lLive = (h: LHist, list: EdLayer[]): LHist => (h.live ? { ...h, now: withIds(list, h.now) } : lSet(h, list));
export const lEnd = (h: LHist): LHist => {
  if (!h.live) return h;
  const start = h.start ?? h.now, base = { past: h.past, now: start, future: h.future };
  return sameList(start, h.now) ? base : step(base, h.now);
};
/** Each is one undo step. i = the layer's place in the list (the list order is the draw order: later is on top). */
export const addLayer = (h: LHist, l: EdLayer) => step(h, withIds([...h.now, l]));
export const updateLayer = (h: LHist, i: number, patch: Partial<EdLayer>) => (h.now[i] ? step(h, h.now.map((l, k) => (k === i ? { ...l, ...patch } : l))) : h);
export const removeLayer = (h: LHist, i: number) => (h.now[i] ? step(h, h.now.filter((_, k) => k !== i)) : h);
export const duplicateLayer = (h: LHist, i: number) => (h.now[i] ? step(h, [...h.now.slice(0, i + 1), { ...h.now[i], id: newLayerId() }, ...h.now.slice(i + 1)]) : h);
const moveTo = (h: LHist, i: number, j: number) => {
  if (!h.now[i]) return h; const k = Math.max(0, Math.min(h.now.length - 1, j)); if (k === i) return h;
  const xs = [...h.now]; const [x] = xs.splice(i, 1); xs.splice(k, 0, x); return step(h, xs);
};
export const forward = (h: LHist, i: number) => moveTo(h, i, i + 1);
export const backward = (h: LHist, i: number) => moveTo(h, i, i - 1);
export const toFront = (h: LHist, i: number) => moveTo(h, i, h.now.length - 1);
export const toBack = (h: LHist, i: number) => moveTo(h, i, 0);

export type Pt = { x: number; y: number };
/** The selected layer on a W×H frame: its four turned corners (for handles), the upright rectangle around them, and its centre. */
export function bounds(l: EdLayer, W: number, H: number, aspect = 1) {
  const p = place(l, W, H, aspect), t = (p.rot * Math.PI) / 180, c = Math.cos(t), s = Math.sin(t);
  const corners: Pt[] = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([dx, dy]) => {
    const x = (dx * p.w) / 2, y = (dy * p.h) / 2; return { x: p.cx + x * c - y * s, y: p.cy + x * s + y * c };
  });
  const xs = corners.map(q => q.x), ys = corners.map(q => q.y);
  return { centre: { x: p.cx, y: p.cy }, corners, box: { left: Math.min(...xs), top: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys) }, w: p.w, h: p.h, rot: p.rot };
}

/** Where a dragged centre may snap: the nine anchor centres for this box size, the picture's middle lines and the safe-area lines. */
export function snapTargets(W: number, H: number, w: number, h: number) {
  const m = MARGIN * Math.min(W, H);
  return {
    anchors: ANCHORS.map(a => { const p = place({ anchor: a, size: w / W }, W, H, h / w); return { anchor: a, x: p.cx, y: p.cy }; }),
    vertical: [m, W / 2, W - m], horizontal: [m, H / 2, H - m],
  };
}
/** The nearest snap within `reach` pixels on each axis (null = none): what a guide line shows while dragging. */
export function snap(pt: Pt, t: ReturnType<typeof snapTargets>, reach = 8): { x: number | null; y: number | null; anchor: string | null } {
  const a = t.anchors.find(q => Math.abs(q.x - pt.x) <= reach && Math.abs(q.y - pt.y) <= reach);
  if (a) return { x: a.x, y: a.y, anchor: a.anchor };
  const near = (v: number, ls: number[]) => ls.reduce<number | null>((b, l) => (Math.abs(l - v) <= reach && (b === null || Math.abs(l - v) < Math.abs(b - v)) ? l : b), null);
  return { x: near(pt.x, t.vertical), y: near(pt.y, t.horizontal), anchor: null };
}

export type ExportAnswer = { url?: string; skipped?: number[]; notApplied?: string[] };
const KIND_WORD: Record<string, string> = { emoji: 'an emoji', moji: 'a VibeMoji', art: 'a drawing', theme: 'a moving background', image: 'a picture that isn’t your own', text: 'a text' };
/** The export's answer in plain words for the screen: its size, and what is not in the saved photo and why (keys for $t). */
export function exportWords(a: ExportAnswer, layers: EdLayer[], W: number, H: number): { size: string; notes: { key: string; text: string }[] } {
  const notes = (a.skipped ?? []).map(i => ({ key: 'app.lib.layerDoc.skipped', text: `Not in the saved photo: ${KIND_WORD[layers[i]?.kind] ?? 'one layer'} (it shows in VibeLoop only)` }));
  if ((a.notApplied ?? []).includes('filter')) notes.push({ key: 'app.lib.layerDoc.filter', text: 'The look (filter) shows in VibeLoop; the saved photo has the original colours' });
  return { size: `${Math.round(W)} × ${Math.round(H)}`, notes };
}

/** The "not available" state: anchors, sizes, picture layers and exports need features.exportLayers exactly true. */
export const available = (features: Record<string, unknown> | undefined) => features?.exportLayers === true;
export const offReason = 'Saving text and stickers into the photo isn’t available right now. They still show in VibeLoop.';

/** One drag frame of layer i (R187, vibeloop1): the finger's point (px, centre of the layer) snaps to the 9 anchors, the centre lines
 *  and the safe area; a snapped anchor is saved as that anchor (placement rule), otherwise as a custom centre (fractions). Returns the
 *  history moved live (no undo step; call lBegin before and lEnd after) and the guide lines to draw (null = none). */
export function dragLayer(h: LHist, i: number, pt: Pt, W: number, H: number, aspect = 1) {
  const l = h.now[i]; if (!l) return { h, guides: { x: null as number | null, y: null as number | null, anchor: null as string | null } };
  const p = place(l, W, H, aspect), s = snap(pt, snapTargets(W, H, p.w, p.h));
  const x = s.x ?? pt.x, y = s.y ?? pt.y;
  const moved: EdLayer = s.anchor ? { ...l, anchor: s.anchor as any, x: undefined, y: undefined } : { ...l, anchor: undefined, x: x / W, y: y / H };
  return { h: lLive(h.live ? h : lBegin(h), h.now.map((q, k) => (k === i ? moved : q))), guides: s };
}
