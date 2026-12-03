// Media viewer gestures as plain maths (no React), so every rule is unit tested. All thresholds live here and nowhere else.
export const VG = { DECIDE_PX: 12, EDGE_PX: 28, TAP_PX: 8, DOUBLE_TAP_MS: 280, LONG_MS: 450, MAX_K: 4, TAP_K: 2, STEP_K: 1.5, SWIPE_PART: 0.22, SWIPE_V: 0.5, CLOSE_PX: 110, FREE_K: 1.02 };
export type View3 = { k: number; x: number; y: number; r: number };   // scale, pan, rotation in degrees
export const HOME: View3 = { k: 1, x: 0, y: 0, r: 0 };
export type Touch = { pageX: number; pageY: number };
export type Axis = 'h' | 'v' | 'pan';

const clamp = (n: number, a: number, b: number) => Math.max(a, Math.min(b, n));
export const dist = (a: Touch, b: Touch) => Math.hypot(a.pageX - b.pageX, a.pageY - b.pageY);
export const angle = (a: Touch, b: Touch) => (Math.atan2(b.pageY - a.pageY, b.pageX - a.pageX) * 180) / Math.PI;
/** Shortest way from one angle to another, -180..180, so passing 180° never spins the photo round. */
export const turn = (from: number, to: number) => { const d = (((to - from) % 360) + 540) % 360 - 180; return d === -180 ? 180 : d; };
/** Two fingers: scale and rotation since they came down. `last` adds up, so more than a full turn works. */
export function pinch(start: { v: View3; d: number }, last: { a: number; r: number }, t: readonly Touch[]): { v: View3; last: { a: number; r: number } } {
  const a = angle(t[0], t[1]), r = last.r + turn(last.a, a), d = dist(t[0], t[1]);
  return { v: { ...start.v, k: clamp(start.d > 0 ? (start.v.k * d) / start.d : start.v.k, 1, VG.MAX_K), r }, last: { a, r } };
}
/** Nearest quarter turn, 0..270. */
export const snap = (deg: number) => ((Math.round(deg / 90) * 90) % 360 + 360) % 360;
export const zoomed = (v: View3) => v.k > VG.FREE_K;
/** How far a zoomed picture may be dragged: never past its own edge. On its side the frame is H×W, fitted, then zoomed. */
export function clampPan(v: View3, W: number, H: number): View3 {
  if (!zoomed(v)) return { ...v, x: 0, y: 0 };
  const side = snap(v.r) % 180 !== 0, f = fit(v.r, W, H) * v.k;
  const mx = Math.max(0, ((side ? H : W) * f - W) / 2), my = Math.max(0, ((side ? W : H) * f - H) / 2);
  return { ...v, x: clamp(v.x, -mx, mx) + 0, y: clamp(v.y, -my, my) + 0 };
}
/** Fingers up: rotation goes to a quarter turn, a picture at about 1× goes home, pan stays inside. */
export const settle = (v: View3, W: number, H: number): View3 => clampPan({ ...v, k: zoomed(v) ? v.k : 1, r: snap(v.r) }, W, H);
/** One finger: which thing moves. null until it has moved enough to tell. Zoomed in, only a swipe that starts at the screen edge and goes inwards changes item. */
export function decide(dx: number, dy: number, v: View3, startX: number, W: number): Axis | null {
  if (Math.max(Math.abs(dx), Math.abs(dy)) < VG.DECIDE_PX) return null;
  const across = Math.abs(dx) > Math.abs(dy);
  if (zoomed(v)) return across && ((startX <= VG.EDGE_PX && dx > 0) || (startX >= W - VG.EDGE_PX && dx < 0)) ? 'h' : 'pan';
  return across ? 'h' : 'v';
}
export type Outcome = 'prev' | 'next' | 'close' | 'up' | 'down' | 'stay';
/** Finger lifted. vertical = there is a feed above/below; without one, dragging down closes and dragging up does nothing. */
export function outcome(axis: Axis | null, dx: number, dy: number, vx: number, vy: number, W: number, vertical: boolean, rtl = false): Outcome {
  if (axis === 'h') { if (Math.abs(dx) < W * VG.SWIPE_PART && !(Math.abs(vx) > VG.SWIPE_V && Math.sign(vx) === Math.sign(dx))) return 'stay'; return (dx < 0) !== rtl ? 'next' : 'prev'; }
  if (axis === 'v') { if (Math.abs(dy) < VG.CLOSE_PX && !(Math.abs(vy) > VG.SWIPE_V && Math.sign(vy) === Math.sign(dy))) return 'stay'; return vertical ? (dy < 0 ? 'up' : 'down') : dy > 0 ? 'close' : 'stay'; }
  return 'stay';
}
export const isTap = (dx: number, dy: number, ms: number) => Math.abs(dx) < VG.TAP_PX && Math.abs(dy) < VG.TAP_PX && ms < VG.LONG_MS;
export const doubleTap = (v: View3): View3 => (zoomed(v) ? { ...HOME, r: v.r } : { ...v, k: VG.TAP_K });
export const zoomBy = (v: View3, f: number, W: number, H: number): View3 => settle({ ...v, k: clamp(v.k * f, 1, VG.MAX_K) }, W, H);
export const quarter = (v: View3): View3 => ({ ...v, x: 0, y: 0, r: snap(v.r + 90) });
/** A turned video: its frame is laid out for the turned screen, so a wide video on its side fills an upright phone. Only the picture turns, not its controls. */
export const turnedFrame = (r: number, W: number, H: number) => { const side = snap(r) % 180 !== 0, w = side ? H : W, h = side ? W : H;
  return { position: 'absolute' as const, left: (W - w) / 2, top: (H - h) / 2, width: w, height: h, transform: [{ rotate: `${snap(r)}deg` }] }; };
export const atHome = (v: View3) => !zoomed(v) && snap(v.r) === 0;
/** A quarter-turned picture is fitted again, so its long side isn't cut off. */
export const fit = (r: number, W: number, H: number) => (snap(r) % 180 ? Math.min(W / H, H / W) : 1);
