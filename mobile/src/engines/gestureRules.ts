// Hand signs (features.handSigns): what a hand in front of the camera means. The camera page says 8 times a second which sign it sees, where the palm is and how many fingers are open; the rules here make
// one clear act out of it, and nothing out of a hand that only passes by. Pure, tested in test/hands.test.ts.
import type { Hand } from './eyeRules';
export type Sign = 'palm' | 'fist' | 'up' | 'down' | 'two' | 'love' | 'point' | 'swipeUp' | 'swipeDown';
export const SIGNS: Sign[] = ['swipeUp', 'swipeDown', 'palm', 'fist', 'up', 'down', 'two', 'love', 'point'];
const NAMES: Record<string, Sign> = { Open_Palm: 'palm', Closed_Fist: 'fist', Thumb_Up: 'up', Thumb_Down: 'down', Victory: 'two', ILoveYou: 'love', Pointing_Up: 'point' };
export type HandSet = { hold: number; rest: number; near: number; signs: Sign[] };
/** hold: how long a sign must stand still (ms); rest: pause after an act (ms); near: how big the hand must be (part of the picture's width), so that somebody far behind does nothing. */
export const HANDS: HandSet = { hold: 700, rest: 1100, near: 0.07, signs: SIGNS };
export type HandState = { sign: Sign | null; since: number; miss: number; done: Sign | null; until: number; way: { at: number; x: number; y: number; w: number }[] };
export const noHand = (): HandState => ({ sign: null, since: 0, miss: 0, done: null, until: 0, way: [] });
const SURE = 0.55, GAP = 260, SWIPE_MS = 650;

/** A quick move of the open hand up or down: at least one and a half hands far, in one direction, and never slowly. */
export function swipeOf(way: HandState['way']): 'swipeUp' | 'swipeDown' | null {
  if (way.length < 3) return null; const b = way[way.length - 1]!;
  for (let i = way.length - 3; i >= 0; i--) {
    const a = way[i]!; if (b.at - a.at > SWIPE_MS) break;
    const l = way.slice(i), dy = b.y - a.y, dx = Math.max(...l.map(p => p.x)) - Math.min(...l.map(p => p.x)), size = l.reduce((s, p) => s + p.w, 0) / l.length;
    if (Math.abs(dy) < Math.max(0.24, size * 1.3) || dx > Math.abs(dy) * 0.8) continue;
    let back = 0; for (let j = 1; j < l.length; j++) if ((l[j]!.y - l[j - 1]!.y) * dy < 0) back += Math.abs(l[j]!.y - l[j - 1]!.y);
    if (back <= Math.abs(dy) * 0.12) return dy < 0 ? 'swipeUp' : 'swipeDown';
  }
  return null;
}

/** One look of the camera. Answers the new state, how far a sign is held (0 to 1, for the ring) and the act, once. */
export function handStep(s: HandState, h: Hand, now: number, o: HandSet = HANDS): { s: HandState; part: number; act: Sign | null } {
  const there = h.w >= o.near, resting = now < s.until;
  if (!there) {      // one missed look does not break a hold
    const miss = s.miss || now; if (now - miss < GAP) return { s: { ...s, miss }, part: s.sign && !resting ? Math.min(1, (now - s.since) / o.hold) : 0, act: null };
    return { s: { ...noHand(), until: s.until }, part: 0, act: null };
  }
  const way = h.o >= 3 || h.n === 'Open_Palm' ? [...s.way.filter(p => now - p.at < SWIPE_MS + 100), { at: now, x: h.x, y: h.y, w: h.w }] : [];
  if (resting) return { s: { ...s, miss: 0, sign: null, since: 0, way: [] }, part: 0, act: null };
  const swipe = swipeOf(way);
  if (swipe && o.signs.includes(swipe)) return { s: { ...noHand(), until: now + o.rest }, part: 0, act: swipe };
  const named = h.s >= SURE ? NAMES[h.n] ?? null : null, sign = named && o.signs.includes(named) ? named : null;
  if (!sign) { const miss = s.miss || now; if (s.sign && now - miss < GAP) return { s: { ...s, miss, way }, part: Math.min(1, (now - s.since) / o.hold), act: null }; return { s: { ...s, sign: null, since: 0, miss: 0, done: null, way }, part: 0, act: null }; }
  if (sign === s.done) return { s: { ...s, sign: null, miss: 0, way }, part: 0, act: null };      // it did its work: the hand has to open or go away first
  const first = way[0], last = way[way.length - 1], moved = sign === 'palm' && !!first && !!last && Math.hypot(last.x - first.x, last.y - first.y) > 0.07;      // a hand on its way is no stop sign yet
  const since = sign === s.sign && !moved ? s.since : now, part = Math.min(1, (now - since) / o.hold);
  if (part >= 1) return { s: { ...noHand(), done: sign, until: now + o.rest }, part: 0, act: sign };
  return { s: { ...s, sign, since, miss: 0, done: null, way }, part, act: null };
}

/** What a sign does in Videos. */
export const IN_VIDEOS: Record<Sign, 'next' | 'back' | 'pause' | 'like' | null> = { swipeUp: 'next', swipeDown: 'back', palm: 'pause', up: 'like', love: 'like', fist: null, two: null, down: null, point: null };
