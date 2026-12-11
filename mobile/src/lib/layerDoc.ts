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

// R187 DRAW (features.drawLayers, OFF): a drawing layer is one EdLayer of kind "draw" whose strokes sit in the box's own 0..1 frame.
// `aspect` is the box's height / width; the server draws it at that shape (backend/app/layers.py, layer_export._draw_tile), with the
// same placement, turn, flip and opacity as every other layer. Pure: the app only builds and edits the list; undo is the history above.
export type Tool = 'pen' | 'marker' | 'highlighter' | 'line' | 'arrow' | 'circle' | 'rect';
export const TOOLS: Tool[] = ['pen', 'marker', 'highlighter', 'line', 'arrow', 'circle', 'rect'];
export const SHAPE_TOOLS: Tool[] = ['line', 'arrow', 'circle', 'rect'];      // exactly two points: the start and the end (or two corners)
export const MAX_STROKES = 200, MAX_POINTS = 400, MAX_DRAW_POINTS = 4000;     // the server's limits (layers.py)
export const MAX_STROKES_PER_LAYER = MAX_STROKES, MAX_POINTS_PER_STROKE = MAX_POINTS;
export type Stroke = { tool: Tool; color: string; width: number; opacity: number; points: [number, number][] };

const unit = (v: number) => Math.min(1, Math.max(0, Number.isFinite(v) ? v : 0));
const r4 = (v: number) => Math.round(v * 10000) / 10000;

/** A stroke the server accepts, or null: a known tool, #RRGGBB, points inside the box (2 to 400; a shape exactly 2), width 0.002–0.2 of the
 *  box width and opacity 0.05–1. Points are clamped and rounded to 4 places, so what is drawn is what is saved. */
export function makeStroke(tool: string, color: string, width: number, opacity: number, pts: [number, number][]): Stroke | null {
  if (!(TOOLS as string[]).includes(tool) || !/^#[0-9A-Fa-f]{6}$/.test(color)) return null;
  const points = pts.map(([x, y]) => [r4(unit(x)), r4(unit(y))] as [number, number]);
  if (points.length < 2 || points.length > MAX_POINTS) return null;
  if ((SHAPE_TOOLS as string[]).includes(tool) && points.length !== 2) return null;
  return { tool: tool as Tool, color, width: Math.min(0.2, Math.max(0.002, width)), opacity: Math.min(1, Math.max(0.05, opacity)), points };
}

/** The drawn path of a stroke in the box's frame: a line for pens and lines, the four sides of a rectangle, 32 points round an ellipse. */
export function pathOf(s: Stroke): [number, number][] {
  const [a, b] = [s.points[0], s.points[s.points.length - 1]];
  if (s.tool === 'rect') return [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]], [a[0], a[1]]];
  if (s.tool === 'circle') {
    const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2, rx = Math.abs(b[0] - a[0]) / 2, ry = Math.abs(b[1] - a[1]) / 2;
    return Array.from({ length: 33 }, (_, i) => [cx + rx * Math.cos((i / 32) * 2 * Math.PI), cy + ry * Math.sin((i / 32) * 2 * Math.PI)] as [number, number]);
  }
  return s.points;
}

/** Distance from p to the segment a–b, with y scaled by the box's aspect so both axes are in the same units (box widths). */
const segDist = (a: [number, number], b: [number, number], p: [number, number], aspect: number) => {
  const ax = a[0], ay = a[1] * aspect, bx = b[0], by = b[1] * aspect, px = p[0], py = p[1] * aspect;
  const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
  const t = L ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / L)) : 0;
  return Math.hypot(ax + t * dx - px, ay + t * dy - py);
};

/** The eraser removes WHOLE strokes: any stroke whose drawn path comes within `radius` (box widths) of the point p. */
export function eraseStrokes(strokes: Stroke[], p: [number, number], radius: number, aspect = 1): Stroke[] {
  return strokes.filter(s => {
    const path = pathOf(s);
    if (path.length === 1) return segDist(path[0], path[0], p, aspect) > radius;
    for (let i = 1; i < path.length; i++) if (segDist(path[i - 1], path[i], p, aspect) <= radius) return false;
    return true;
  });
}

/** A drawing layer at its place. `size` is a part of the picture's width; the default is the whole picture (aspect = its height / width). */
export function drawLayer(strokes: Stroke[], aspect: number, at: { x?: number; y?: number; size?: number } = {}): EdLayer {
  return { kind: 'draw', value: 'draw', x: at.x ?? 0.5, y: at.y ?? 0.5, size: at.size ?? 1, aspect: Math.min(5, Math.max(0.2, aspect)), strokes: strokes.slice(0, MAX_STROKES), scale: 1, rot: 0, color: '#FFFFFF', photo: 0 } as EdLayer;
}

/** A stroke added to a drawing layer, or the layer unchanged when it is full (the server would refuse the whole layer). */
export function addStroke(layer: EdLayer, s: Stroke): EdLayer {
  const strokes = (layer.strokes as Stroke[] | undefined) ?? [];
  const points = strokes.reduce((n, x) => n + x.points.length, 0) + s.points.length;
  return strokes.length >= MAX_STROKES || points > MAX_DRAW_POINTS ? layer : { ...layer, strokes: [...strokes, s] };
}

/** The eraser on a drawing layer: the layer without the strokes it touched, or null when none are left (remove the layer). */
export function eraseFromLayer(layer: EdLayer, p: [number, number], radius: number): EdLayer | null {
  const left = eraseStrokes((layer.strokes as Stroke[] | undefined) ?? [], p, radius, Number(layer.aspect) || 1);
  return left.length ? { ...layer, strokes: left } : null;
}

/** One draw layer for one photo's R90 strokes (post.canvas.drawing, DrawPad), or null when it has none that are valid. The same mapping as
 *  backend/app/layer_draw.py from_r90: width / 360 (R90 draws a stroke at width × box/360), a pen, opacity 1, the points as they are, the
 *  stroke limits. Malformed strokes are skipped, never a crash. Runs only when the author opens a post to edit and saves it again. */
export function fromR90(drawing: unknown, photo: number, aspect: number): EdLayer | null {
  if (!Array.isArray(drawing)) return null;
  const strokes: Stroke[] = []; let total = 0;
  for (const s of drawing as any[]) {
    if (strokes.length >= MAX_STROKES_PER_LAYER) break;
    if (!s || typeof s !== 'object' || Number(s.photo ?? 0) !== photo || !/^#[0-9A-Fa-f]{6}$/.test(String(s.color))) continue;
    const f = s.points;
    if (!Array.isArray(f) || f.length < 4 || f.length % 2 || f.some((n: unknown) => typeof n !== 'number' || n < 0 || n > 1)) continue;
    let pts: [number, number][] = [];
    for (let i = 0; i < f.length; i += 2) pts.push([f[i], f[i + 1]]);
    if (pts.length > MAX_POINTS_PER_STROKE) {                                   // an even pick that keeps the first and the last point
      const step = (pts.length - 1) / (MAX_POINTS_PER_STROKE - 1);
      pts = Array.from({ length: MAX_POINTS_PER_STROKE }, (_, i) => pts[Math.round(i * step)]);
    }
    if (total + pts.length > MAX_DRAW_POINTS) break;
    total += pts.length;
    const w = Math.round(Math.min(0.2, Math.max(0.002, Number(s.width) / 360)) * 10000) / 10000;
    const st = makeStroke('pen', String(s.color), w, 1, pts);
    if (st) strokes.push(st);
  }
  if (!strokes.length) return null;
  return { ...drawLayer(strokes, aspect, { x: 0.5, y: 0.5, size: 1 }), photo };
}
