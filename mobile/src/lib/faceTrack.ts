// Where a lens sits: the head of a face the phone found, in the lens drawings' own units (eyes at -9 and 9), how far it is turned, how open the mouth is and
// whether the eyes are shut. A real face is longer than the drawn ones on the page, so the mouth's place and the face's length are measured. Smoothed by the
// admin's "grip". Pure (test/lens30.test.ts). Nothing about a face is kept or sent.
import type { Face, Pt } from './faceLens';
import { clamp, near } from './pen';
/** x, y: the middle of the head on the screen; z: one unit in points; ox, oy: where the face points; m: mouth 0 to 1; b: eyes shut 0 to 1; my: the mouth's height in units; v: how much longer than the drawn face. */
export type Head = { x: number; y: number; rot: number; z: number; ox: number; oy: number; m: number; b: number; my: number; v: number };
export type Eyes = { left?: number; right?: number };
/** base: how far below the eyes this person's lower lip is with the mouth closed (0 = not known yet). */
export type Follow = { head: Head | null; base: number };
export const newFollow = (): Follow => ({ head: null, base: 0 });
// most grown-up faces, in eighteenths of the space between the eyes
const NOSE = 13, LIP = 22, LIPS = 3.5;
/** The head as it is in this one picture. */
export function headOf(f: Face, eyes?: Eyes, base = 0): Head & { drop: number } {
  const tilt = ((f.roll ?? 0) * Math.PI) / 180; const E: Pt | null = f.leftEye && f.rightEye ? { x: (f.leftEye.x + f.rightEye.x) / 2, y: (f.leftEye.y + f.rightEye.y) / 2 } : null;
  const [l, r] = f.leftEye && f.rightEye && f.leftEye.x > f.rightEye.x ? [f.rightEye, f.leftEye] : [f.leftEye, f.rightEye]; const rot = l && r ? Math.atan2(r.y - l.y, r.x - l.x) : tilt;
  const gap = l && r ? Math.hypot(r.x - l.x, r.y - l.y) / 18 : 0; const z = Math.max(gap, f.width / 47, 0.05);      // a turned head has its eyes close together, its box stays wide
  const mid = E ?? { x: f.x + f.width / 2, y: f.y + f.height * 0.42 }; const C = Math.cos(rot), S = Math.sin(rot); const own = (p?: Pt | null) => (p ? { x: ((p.x - mid.x) * C + (p.y - mid.y) * S) / z, y: ((p.y - mid.y) * C - (p.x - mid.x) * S) / z } : null);
  const n = own(f.nose), o = own(f.mouth); const ox = n ? clamp(n.x * 1.1, -5, 5) : 0, oy = n ? clamp((n.y - NOSE) * 0.7, -4, 4) : 0; const drop = o ? o.y : 0; const shut = base || LIP;
  const open = eyes && eyes.left !== undefined && eyes.right !== undefined ? 1 - (eyes.left + eyes.right) / 2 : 0; const my = (drop ? shut + Math.max(0, drop - shut) / 2 : LIP) - LIPS; const rest = shut - LIPS - 1;
  return { x: mid.x - ox * C * z - S * (1 - oy) * z, y: mid.y - ox * S * z + C * (1 - oy) * z, rot, z, ox, oy, m: drop ? clamp((drop / shut - 1.05) / 0.24) : 0, b: clamp(open), my: my + oy - 1, v: clamp(1 + ((rest + 1) / 15.5 - 1) * 0.55, 0.95, 1.3), drop };
}
const strip = ({ drop: _d, ...h }: Head & { drop: number }): Head => h;
/** One step towards the face. grip 5 to 100: how firmly it holds on. No face: the last head stays where it is and its mouth closes. */
export function follow(s: Follow, f: Face | null, eyes: Eyes | undefined, grip: number, dt: number): Follow {
  if (!f) return s.head ? { ...s, head: { ...s.head, m: near(s.head.m, 0, 8, dt) } } : s;
  const to = headOf(f, eyes, s.base); const base = to.drop ? (s.base ? (to.drop < s.base ? near(s.base, to.drop, 4, dt) : near(s.base, to.drop, 0.05, dt)) : clamp(to.drop, 14, LIP * 1.08)) : s.base;
  const h = s.head; if (!h || Math.hypot(to.x - h.x, to.y - h.y) > to.z * 90) return { base, head: strip(to) };      // another face, or a jump: start there
  const k = 2 + grip * 0.35; const turn = to.rot - h.rot - Math.round((to.rot - h.rot) / (Math.PI * 2)) * Math.PI * 2;
  return { base, head: { x: near(h.x, to.x, k, dt), y: near(h.y, to.y, k, dt), rot: near(h.rot, h.rot + turn, k, dt), z: near(h.z, to.z, k * 0.7, dt), ox: near(h.ox, to.ox, k, dt), oy: near(h.oy, to.oy, k, dt), m: near(h.m, to.m, 14, dt), b: near(h.b, to.b, 24, dt), my: near(h.my, to.my, k, dt), v: near(h.v, to.v, 2, dt) } };
}
/** Which head each face belongs to: the nearest one that is still free, or -1 for a new face. */
export function pair(heads: (Head | null)[], faces: Face[]): number[] {
  const free = new Set(heads.map((_h, i) => i)); return faces.map(f => { let best = -1, d = Infinity; for (const i of free) { const h = heads[i]; if (!h) continue; const q = Math.hypot(h.x - f.x - f.width / 2, h.y - f.y - f.height / 2); if (q < d && q < f.width * 1.3) { d = q; best = i; } } if (best >= 0) free.delete(best); return best; });
}
