// R90 drawing on posts = the server's existing Darkroom drawing (vibeloop2, routes_signature.py; features.darkroom):
// PUT /posts/{pid}/canvas {drawing: [{color: "#RRGGBB", width: 1–40, photo: 0..19, points: [x0,y0,x1,y1,…] in 0..1]}];
// 4–1000 numbers per stroke, ≤40 strokes, ≤8000 numbers in all; returned as post.canvas.drawing. Pure (test/drawPath.test.ts).
export type Pt = [number, number]; export type Stroke = Pt[];
export type ServerStroke = { color: string; width: number; photo: number; points: number[] };
export const MAX_STROKES = 40, MAX_NUMS = 1000, MAX_TOTAL = 8000;
const HEX = /^#[0-9A-Fa-f]{6}$/; const c01 = (n: number) => Math.max(0, Math.min(1, n));
/** Drop points closer than `min` (picture units) to the last kept one; keep the last; at most `cap` points. */
export function thin(st: Stroke, min = 0.006, cap = MAX_NUMS / 2): Stroke {
  const out: Stroke = []; for (const p of st) { const q = out[out.length - 1]; if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) >= min) out.push(p); }
  const last = st[st.length - 1]; if (last && out.length && out[out.length - 1] !== last) out.push(last);
  if (out.length <= cap) return out; const step = out.length / cap; return Array.from({ length: cap }, (_, i) => out[Math.floor(i * step)]);
}
/** Finger strokes (0..1) → what the server stores; strokes past the limits are left out whole, never cut. */
export function toServer(strokes: { pts: Stroke; color: string; width: number }[], photo = 0): ServerStroke[] {
  const out: ServerStroke[] = []; let total = 0;
  for (const s of strokes) {
    if (out.length >= MAX_STROKES) break; const pts = thin(s.pts.map(([x, y]) => [c01(x), c01(y)] as Pt)); if (pts.length < 2 || total + pts.length * 2 > MAX_TOTAL) continue;   // the server counts NUMBERS (x and y), ≤8000 in all
    total += pts.length * 2; out.push({ color: HEX.test(s.color) ? s.color : '#FFFFFF', width: Math.max(1, Math.min(40, Math.round(s.width))), photo, points: pts.flatMap(([x, y]) => [Number(x.toFixed(4)), Number(y.toFixed(4))]) });
  }
  return out;
}
/** post.canvas.drawing → strokes to draw for one photo; anything malformed is skipped (never a crash). */
export function fromServer(d: unknown, photo = 0): { pts: Stroke; color: string; width: number }[] {
  if (!Array.isArray(d)) return [];
  return d.filter((s: any) => s && (s.photo ?? 0) === photo && HEX.test(s.color) && Array.isArray(s.points) && s.points.length >= 4 && s.points.length % 2 === 0
      && s.points.every((n: unknown) => typeof n === 'number' && n >= 0 && n <= 1))
    .map((s: any) => ({ color: s.color, width: Math.max(1, Math.min(40, Number(s.width) || 4)), pts: Array.from({ length: s.points.length / 2 }, (_, i) => [s.points[2 * i], s.points[2 * i + 1]] as Pt) }));
}
/** An SVG path for a w×h box. */
export const svgD = (strokes: Stroke[], w: number, h: number) => strokes.map(st => st.map(([x, y], i) => `${i ? 'L' : 'M'}${(x * w).toFixed(1)} ${(y * h).toFixed(1)}`).join(' ')).join(' ');
export const drawingOn = (f: Record<string, unknown> | null | undefined) => f?.darkroom === true && f?.canvasPosts === true;   // PUT /canvas needs canvasPosts too
