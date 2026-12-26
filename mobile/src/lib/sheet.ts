// Photos (and words as a see-through picture) laid on one sheet and kept as a JPEG on this phone. Used by the photo booth, the collage and the two-way photo.
import { openPic } from './artStage';
import { type Box, coverPart } from './collagePlan';
import { offScreen } from './glBake';
import { madeFrom } from './mineMark';
import { Pen, type Pt, Shape, triangles } from './pen';
import { PenStage } from './penStage';
export type OnSheet = Box & { uri: string; pw: number; ph: number; round?: number; mono?: boolean; /** a heart or a circle instead of a box */ shape?: 'circle' | 'heart'; /** a see-through picture, not cut to fit */ clear?: boolean; /** a line round it */ line?: { w: number; c: string } };
export const HEART: Pt[] = (() => { const s = new Shape('M0 9C-8 3-10-1-10-4.500-10-8-7.500-10-5-10-2.500-10-1-8.500 0-6.500 1-8.500 2.500-10 5-10 7.500-10 10-8 10-4.500 10-1 8 3 0 9Z', 10); return s.subs[0].p; })();
/** The edge of one place on the sheet. */
export function edge(o: OnSheet): Pt[] { const { x, y, w, h } = o; if (o.shape === 'heart') return HEART.map(([a, b]): Pt => [x + w / 2 + (a / 20) * w, y + h / 2 + ((b + 0.5) / 19) * h]); const s = new Shape(); if (o.shape === 'circle') s.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, Math.PI * 2, 64); else { const r = Math.min(o.round ?? 0, w / 2, h / 2); if (r < 0.5) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]; s.moveTo(x + r, y); for (const [cx, cy, a] of [[x + w - r, y + r, -1], [x + w - r, y + h - r, 0], [x + r, y + h - r, 1], [x + r, y + r, 2]]) s.ellipse(cx, cy, r, r, 0, (a * Math.PI) / 2, ((a + 1) * Math.PI) / 2, 32); } return s.subs[0].p; }
export async function makeSheet(W: number, H: number, back: string, list: OnSheet[], most = 1600) {
  const k = Math.min(1, most / Math.max(W, H)), w = Math.round(W * k), h = Math.round(H * k); const src = new Map<string, any>(); for (const o of list) if (!src.has(o.uri)) src.set(o.uri, await openPic(o.uri));
  const made = await offScreen(w, h, gl => { const st = new PenStage(gl); const pen = new Pen(W / w); pen.fillStyle = back; pen.fillRect(0, 0, W, H); st.draw([{ pen, head: null, size: 1 }], W, H, w, h);
    for (const o of list) { pen.reset(); st.picture(src.get(o.uri)); const P = edge(o); if (o.line) { const s = new Shape(); s.subs = [{ p: P, closed: true }]; pen.strokeStyle = o.line.c; pen.lineWidth = o.line.w * 2; pen.stroke(s); } const [a, b, c, d] = o.clear ? [0, 0, 1, 1] : coverPart(o.pw, o.ph, o.w, o.h); const at = new Map(P.map((p, i) => [p, i]));
      const T = triangles(P).map(t => t.map(p => at.get(p) ?? P.findIndex(q => q[0] === p[0] && q[1] === p[1])) as [number, number, number]); pen.piece(P, P.map(([x, y]): Pt => [a + ((x - o.x) / o.w) * (c - a), b + ((y - o.y) / o.h) * (d - b)]), P.map(() => 1), T, '#ffffff', o.clear ? 6 : o.mono ? 5 : false); st.draw([{ pen, head: null, size: 1 }], W, H, w, h, false, true); }
    return true; });
  if (made) madeFrom(made.uri, ...list.map(o => o.uri)); return made;
}
