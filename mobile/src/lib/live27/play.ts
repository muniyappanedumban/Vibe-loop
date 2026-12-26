// The seven light games (live engines 108 to 114). What a run, a door, a duel and a tower are made of. Pure (test/live27.play.test.ts).
import type { LiveRules } from '../useGameLink';
export const LIGHT = ['ghostRun', 'secretDoor', 'lightHockey', 'laserLine'] as const;
export type LightGame = (typeof LIGHT)[number];
export const isLight = (k: string): k is LightGame => (LIGHT as readonly string[]).includes(k);
/** Puzzle 1 is 26 Dec 2026; the day changes at midnight in India, as on the server (backend app/live_games.py). */
export const puzzleOf = (now: number) => Math.floor((now + 19_800_000) / 86_400_000) - 20_813 + 1;

export type Run = { s: number; x: number[]; t: number[] };
const GATES = 24, whole = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v);
/** A whole run, or null: kept on the phone, so anything may have become of it. */
export const goodRun = (r: any): Run | null => (r && whole(r.s) && [r.x, r.t].every(q => Array.isArray(q) && q.length === GATES && q.every(whole)) ? { s: r.s, x: r.x, t: r.t } : null);
/** The page says a run in two parts: where at each gate, then the speed and when. */
export function runFrom(rx: unknown, rt: unknown): Run | null { const [s, t] = String(rt ?? '').split(';'), n = (q?: string) => (q ? q.split(',').map(Number) : []); return goodRun({ s: Number(s), x: n(String(rx ?? '')), t: n(t) }); }

/** Whose ring is whose: the players in turn, so that somebody who leaves hands theirs on. */
export const ringOwner = (players: string[], ring: number) => players[ring % Math.max(1, players.length)];
/** "2,-14" from the page: a ring and where it stands. */
export function turnOf(v: unknown): { ring: number; at: number } | null { const [r, a] = String(v).split(',').map(Number); return whole(r) && whole(a) && r >= 0 && r < 4 && Math.abs(a) <= 180 ? { ring: r, at: a } : null; }

/** One phone's view of the table: `puck` is [number, 0 on my half | 1 on theirs, x, y, speed x, speed y]; my half is always the lower one. */
export type Table = { a: number; b: number; puck: number[]; me: number[]; yo: number[] | null; winner: number | null };
export const TOP = 7;
const serve = (n: number) => [n, 0, 180, 252, n % 2 ? 60 : -60, 170], seven = (a: number, b: number) => (a >= TOP ? 0 : b >= TOP ? 1 : null), nums = (v: unknown, n: number) => { const q = String(v).split(',').map(Number); return q.length === n && q.every(Number.isFinite) ? q.map(x => Math.round(x)) : null; };
/** The puck went over to them. */
export const overOf = (g: Table, v: unknown): Table => { const q = nums(v, 3); return !q || g.puck[1] !== 0 || g.winner !== null ? g : { ...g, puck: [g.puck[0]! + 1, 1, q[0]!, 240, q[1]!, q[2]!] }; };
/** It went into my goal: only the phone that got it says so. */
export const lostOf = (g: Table): Table => (g.puck[1] !== 0 || g.winner !== null ? g : { ...g, b: g.b + 1, puck: serve(g.puck[0]! + 1), winner: seven(g.a, g.b + 1) });
export const standOf = (g: Table, v: unknown): Table => { const q = nums(v, 2); return q ? { ...g, me: q } : g; };
export const HOCKEY: LiveRules<Table> = {
  start: iServe => ({ a: 0, b: 0, puck: iServe ? serve(1) : [1, 1, 180, 228, 0, 0], me: [180, 400], yo: null, winner: null }),
  event: (was, now) => (was.puck[0] === now.puck[0] ? null : now.b > was.b ? [2, 0, 0, 0, now.a, now.b] : [1, now.puck[2]!, now.puck[4]!, now.puck[5]!, now.a, now.b]),
  // their table is mine turned round by half
  apply: (g, v) => { if (v.length !== 6) return g; const n = g.puck[0]! + 1; if (v[0] === 2) { const a = Math.min(TOP, Math.max(g.a, v[5]!)); return { ...g, a, puck: [n, 1, 180, 228, 0, 0], winner: seven(a, g.b) }; } return { ...g, puck: [n, 0, 360 - v[1]!, 240, -v[2]!, -v[3]!] }; },
  stand: g => [360 - g.me[0]!, 480 - g.me[1]!],
  at: (g, p) => (p.length === 2 ? { ...g, yo: p } : g),
};

type Media = { id?: string; at: number; from?: string; kind?: string; attachment?: { url?: string; kind?: string; mime?: string } | null };
/** Blocks for a tower: photos of the last seven days of this chat, first the newest of each person, then the rest; twelve at most. One that opens only once is never taken. */
export function blocksOf(items: Media[], now: number): { url: string; from: string }[] {
  const L = items.filter(x => x?.kind !== 'snap' && x?.kind !== 'viewonce' && x?.attachment?.url && x.attachment.kind !== 'video' && !String(x.attachment.mime ?? '').startsWith('video/') && now - x.at < 7 * 86_400_000).sort((a, b) => b.at - a.at);
  const seen = new Set<string>(), first = L.filter(x => { const k = x.from ?? ''; if (seen.has(k)) return false; seen.add(k); return true; });
  return [...first, ...L.filter(x => !first.includes(x))].slice(0, 12).map(x => ({ url: x.attachment!.url!, from: x.from ?? '' }));
}
