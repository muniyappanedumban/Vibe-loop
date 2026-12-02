// R90 drawing on posts (features.postDrawing, OFF): a freehand drawing is a layer of kind "draw" whose value is a compact path
// on a 0..1000 grid: "M12,30L40,52…|M…" (up to 5 strokes, 1500 chars). Same rule as backend/app/layers.py. Pure (test/drawPath.test.ts).
export type Pt = [number, number]; export type Stroke = Pt[];
export const GRID = 1000, MAX_STROKES = 5, MAX_POINTS = 300, MAX_CHARS = 1500, MAX_DRAWS = 3;
const ONE = /^M\d{1,4},\d{1,4}(L\d{1,4},\d{1,4}){0,300}$/;
export const drawOk = (v: unknown): v is string => typeof v === 'string' && v.length > 0 && v.length <= MAX_CHARS
  && v.split('|').length <= MAX_STROKES && v.split('|').every(s => ONE.test(s) && (s.match(/\d+/g) ?? []).every(n => Number(n) <= GRID));
/** Drop points closer than `min` grid units to the last kept one, keep the ends, cap the count. */
export function thin(st: Stroke, min = 6): Stroke {
  const out: Stroke = []; for (const p of st) { const q = out[out.length - 1]; if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) >= min) out.push(p); }
  const last = st[st.length - 1]; if (last && out[out.length - 1] !== last && out.length > 0) out.push(last);
  if (out.length <= MAX_POINTS) return out; const step = out.length / MAX_POINTS; return Array.from({ length: MAX_POINTS }, (_, i) => out[Math.floor(i * step)]);
}
const g = (n: number) => Math.max(0, Math.min(GRID, Math.round(n * GRID)));
/** Strokes in 0..1 picture units → the stored value; strokes that don't fit are left out (the newest ones), never cut mid-way. */
export function encode(strokes: Stroke[]): string {
  const parts: string[] = [];
  for (const st of strokes.slice(0, MAX_STROKES)) {
    const pts = thin(st.map(([x, y]) => [g(x), g(y)] as Pt)); if (!pts.length) continue;
    const s = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x},${y}`).join('');
    if ([...parts, s].join('|').length > MAX_CHARS) break; parts.push(s);
  }
  return parts.join('|');
}
/** The stored value → strokes in 0..1 units; anything malformed gives nothing (drawn as nothing, never a crash). */
export function decode(v: unknown): Stroke[] {
  if (!drawOk(v)) return [];
  return v.split('|').map(s => (s.match(/\d+,\d+/g) ?? []).map(p => { const [x, y] = p.split(',').map(Number); return [x / GRID, y / GRID] as Pt; }));
}
/** An SVG path for a w×h box. */
export const svgD = (strokes: Stroke[], w: number, h: number) => strokes.map(st => st.map(([x, y], i) => `${i ? 'L' : 'M'}${(x * w).toFixed(1)} ${(y * h).toFixed(1)}`).join(' ')).join(' ');
export const drawingOn = (f: Record<string, unknown> | null | undefined) => f?.postDrawing === true;
