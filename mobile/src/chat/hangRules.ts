// Hangout (features.hangout, OFF): where people stand on the floor of a group voice call, and how loud a voice is at that distance. Pure (tested).
export type At = [number, number];      // percent of the floor: left to right, back to front
export const EDGE = { left: 9, right: 91, top: 14, bottom: 86 };
export const hold = (x: number, y: number): At => [Math.round(Math.max(EDGE.left, Math.min(EDGE.right, x))), Math.round(Math.max(EDGE.top, Math.min(EDGE.bottom, y)))];
/** A place that came from another phone; anything else = not known. */
export const cleanAt = (v: unknown): At | null => (Array.isArray(v) && v.length === 2 && v.every(n => typeof n === 'number' && Number.isFinite(n)) ? hold(v[0], v[1]) : null);
/** Where a person stands before they walk: the same on every phone, because it follows the order of the ids. */
export function standAt(id: string, ids: string[]): At {
  const all = [...new Set([...ids, id])].sort(), a = (all.indexOf(id) / all.length) * 2 * Math.PI, r = all.length < 2 ? 0 : 1;
  return hold(50 + 22 * r * Math.sin(a), 50 - 20 * r * Math.cos(a));
}
/** 1 = side by side, 0 = too far to hear. */
export const near = (a: At, b: At): number => Math.max(0, Math.min(1, 1.12 - Math.hypot((a[0] - b[0]) * 0.9, (a[1] - b[1]) * 0.8) / 52));
/** The loudness of a voice, 0 to 1. It falls softly and never jumps. */
export const loud = (a: At, b: At): number => Math.round(near(a, b) ** 1.6 * 100) / 100;
export const heard = (v: number): 'well' | 'soft' | 'not' => (v >= 0.5 ? 'well' : v > 0.02 ? 'soft' : 'not');
/** A step beside somebody, on the side with room. */
export const beside = (p: At): At => hold(p[0] + (p[0] > 50 ? -15 : 15), p[1] + 3);
export const PLACES = { night: ['#0B1440', '#1C2C78'], neon: ['#2A0B45', '#6A1E78'], camp: ['#2B1C2E', '#7A3B1E'], loft: ['#1D1833', '#4B3F78'], rain: ['#0A2138', '#1F5170'] } as const;
export type Place = keyof typeof PLACES;
export const nextPlace = (p: Place): Place => { const k = Object.keys(PLACES) as Place[]; return k[(k.indexOf(p) + 1) % k.length]!; };
/** Telling the others where I stand: at most five times a second while walking, and always the last step. */
export function sender(send: (a: At) => void, gap = 200, now: () => number = Date.now) {
  let last = 0, timer: any = null, wait: At | null = null;
  const go = () => { timer = null; if (!wait) return; last = now(); const a = wait; wait = null; send(a); };
  return { put: (a: At) => { wait = a; const left = gap - (now() - last); if (left <= 0) { clearTimeout(timer); go(); } else if (!timer) timer = setTimeout(go, left); }, stop: () => { clearTimeout(timer); timer = null; wait = null; } };
}
