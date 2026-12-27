// The rules of the Friends engines (26 Dec 2026, all OFF) without a screen. Pure (test/friendParts.test.ts).
// ---- friend orbit: near 1 = the inner ring (46), 0 = the outer one (112), in a box 220 by 390 with me at 110, 192 ----
export const RINGS = [46, 68, 90, 112], ME = { x: 110, y: 192 };
export const radius = (near: number) => 112 + (46 - 112) * Math.max(0, Math.min(1, near));
/** Seconds for one round: the closer, the quicker. null: the admin wants them to stand still. */
export const roundSec = (r: number, speed: number) => (speed > 0 ? (Math.PI * 2) / ((speed / 100) * (34 / r)) : null);
export const onRing = (a: number, r: number) => ({ x: ME.x + Math.cos(a) * r * 0.88, y: ME.y + Math.sin(a) * r * 1.22 });
/** A tap pulls a friend closer on this phone. It wears off in a week. */
export const PULL = 0.3, WEEK = 7 * 86_400_000;
export const pulled = (near: number, at: number | undefined, now: number) => Math.min(1, near + (at && now - at < WEEK ? PULL * (1 - Math.max(0, now - at) / WEEK) : 0));
export const keepPulls = (p: Record<string, number>, now: number) => Object.fromEntries(Object.entries(p).filter(([, at]) => Number.isFinite(at) && now - at < WEEK).slice(-60));

// ---- daily moment ----
export const secsLeft = (at: number, sec: number, now: number) => Math.max(0, Math.ceil((at + sec * 1000 - now) / 1000));
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
/** Mine first, three in a row. */
export const boxH = (n: number, room = 264) => Math.min(78, room / Math.ceil(n / 3) - 5);

// ---- week recap ----
export type Recap = { made: number; people: { id: string; name: string; hue: number; avatar?: string | null; part: number }[]; minutes: number; messages: number; vibe: 'early' | 'day' | 'evening' | 'night' | null; peak: number | null };
export type CardKind = 'made' | 'people' | 'time' | 'vibe';
/** Only cards that have something to say; what was made is always there. */
export const cardsOf = (r: Recap): CardKind[] => ['made', ...(r.people.length ? ['people'] : []), ...(r.minutes > 0 || r.messages > 0 ? ['time'] : []), ...(r.vibe ? ['vibe'] : [])] as CardKind[];
export const smooth = (a: number, b: number, t: number) => { const u = Math.max(0, Math.min(1, (t - a) / (b - a))); return u * u * (3 - 2 * u); };
/** Overshoots a little and settles: 0 at 0, 1 from 1 on. */
export const back = (u: number) => { const x = Math.max(0, Math.min(1, u)) - 1; return x * x * (2.7 * x + 1.7) + 1; };

// ---- vibe deck ----
/** 1 = say hi, -1 = pass, 0 = the card goes back. A quick flick counts from half the way. */
export const flick = (dx: number, need: number, speed = 0): -1 | 0 | 1 => { const far = Math.abs(dx) > need || (Math.abs(dx) > need / 2 && Math.abs(speed) > 0.6 && Math.sign(speed) === Math.sign(dx)); return far ? (dx > 0 ? 1 : -1) : 0; };

// ---- audio room ----
export type Seat = { id: string; muted: boolean; hand: boolean };
/** WebRTC levels are small numbers (0.05 is speech, 0.5 a shout): 0 to 1 as people hear it. */
export const loud = (level: number) => (level > 0 ? Math.min(1, Math.pow(Math.min(1, level), 0.45)) : 0);
/** Rings light up from the admin's trigger on. */
export const speaks = (l: number, trigger: number) => l * 100 >= Math.max(5, trigger);
/** Taking turns: who holds the open microphone now. */
export const holder = (seats: Seat[]) => seats.filter(s => !s.muted).map(s => s.id).sort()[0] ?? null;
/** Taking turns: may this one open the microphone? When nobody speaks, the first raised hand comes first, in the same order on every phone. */
export function mayOpen(me: string, seats: Seat[]): boolean { if (seats.some(s => !s.muted && s.id !== me)) return false; const hands = seats.filter(s => s.hand).map(s => s.id).sort(); return !hands.length || hands[0] === me; }
/** Where people sit on the stage, in a box 220 wide. */
export const seatAt = (i: number, n: number) => ({ x: 110 + (i % 2 ? 50 : -50) * (n === i + 1 && n % 2 ? 0 : 1), y: n > 4 ? 46 + Math.floor(i / 2) * 78 : 56 + Math.floor(i / 2) * 100 });
export const stageH = (n: number) => (n > 4 ? 78 * Math.ceil(n / 2) + 14 : 100 * Math.ceil(n / 2) + 16);

/** Where people sit in a talk room: a ring in a box 220 wide and RING_H high, the first at the top, clockwise. Two sit side by side. */
export const RING_H = 216, RING_MAX = 8;
export const ringAt = (i: number, n: number) => { const a = (i / Math.max(1, n)) * Math.PI * 2 - (n === 2 ? Math.PI : Math.PI / 2); return { x: Math.round(110 + 76 * Math.cos(a)), y: Math.round(104 + 76 * Math.sin(a)) }; };

// ---- friend map ----
export type Spot = { id: string; x: number; y: number };
/** Friends whose marks touch become one. Order doesn't matter: the first of a group keeps its place. */
export function together<T extends Spot>(list: T[], px = 34): T[][] { const out: T[][] = []; for (const p of list) { const g = out.find(o => Math.hypot(o[0].x - p.x, o[0].y - p.y) < px); if (g) g.push(p); else out.push([p]); } return out; }
/** The closest zoom at which everybody fits into w by h with a margin. */
export function fitAll(pts: { lat: number; lng: number }[], w: number, h: number, world: (p: { lat: number; lng: number }, z: number) => { x: number; y: number }, most = 15, least = 4): { mid: { lat: number; lng: number }; z: number } {
  const la = pts.map(p => p.lat), ln = pts.map(p => p.lng), mid = { lat: (Math.min(...la) + Math.max(...la)) / 2, lng: (Math.min(...ln) + Math.max(...ln)) / 2 };
  for (let z = most; z > least; z--) { const q = pts.map(p => world(p, z)), dx = Math.max(...q.map(p => p.x)) - Math.min(...q.map(p => p.x)), dy = Math.max(...q.map(p => p.y)) - Math.min(...q.map(p => p.y)); if (dx <= w * 0.7 && dy <= h * 0.6) return { mid, z }; }
  return { mid, z: least };
}
/** Metres to dots of the map at this zoom. */
export const metresPx = (m: number, lat: number, z: number) => (m / (156543.03 * Math.cos((lat * Math.PI) / 180))) * 2 ** z;
