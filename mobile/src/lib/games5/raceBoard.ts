// The drawn board of Ashta Chamma (5 × 5) and Chowka Bara (a cross in 7 × 7). race.ts counts squares 0, 1, 2 …; here each number gets its place: one closed way over every
// square, the same from both sides, so two pawns on the same square of the rules also stand on the same square of the board. The rules stay in race.ts.
import { RACE, type Race, type RaceId } from './race';
export type Cell = readonly [number, number];
const turn = (n: number, half: Cell[]): Cell[] => [...half, ...half.map(([x, y]) => [n - 1 - x, n - 1 - y] as const)];
export const BOARD: Record<RaceId, { n: number; way: Cell[] }> = {
  ashtachamma: { n: 5, way: turn(5, [[2, 4], [3, 4], [4, 4], [4, 3], [3, 3], [3, 2], [4, 2], [4, 1], [4, 0], [3, 0], [3, 1], [2, 1]]) },
  chowkabara: { n: 7, way: turn(7, [[3, 6], [4, 6], [4, 5], [3, 5], [3, 4], [4, 4], [5, 4], [6, 4], [6, 3], [6, 2], [5, 2], [5, 3], [4, 3], [4, 2], [4, 1], [4, 0]]) } };
/** Where a pawn stands: a square, the middle when it is done, or null while it waits outside. */
export function cellOf(id: RaceId, players: number, player: number, step: number): Cell | null {
  const { n, way } = BOARD[id], len = RACE[id].len; if (step < 0) return null; if (step >= len) return [(n - 1) / 2, (n - 1) / 2];
  return way[(step + player * (len / players)) % len];
}
/** The squares a pawn passes from one step to the next; a jump (sent out, or a new game) is only its end. */
export function walk(id: RaceId, players: number, player: number, from: number, to: number): Cell[] {
  const end = cellOf(id, players, player, to); if (!end) return []; if (from < 0 || to <= from) return [end];
  return Array.from({ length: to - from }, (_, i) => cellOf(id, players, player, from + i + 1)!);
}
/** Pawns on one square stand a little apart: which place this one has, and how many there are. */
export function crowd(r: Race, player: number, pawn: number): { i: number; of: number } {
  const me = cellOf(r.id, r.players, player, r.pawns[player][pawn]); if (!me) return { i: 0, of: 1 }; const same: string[] = [];
  r.pawns.forEach((ps, p) => ps.forEach((st, k) => { const c = cellOf(r.id, r.players, p, st); if (c && c[0] === me[0] && c[1] === me[1]) same.push(`${p}.${k}`); }));
  return { i: same.indexOf(`${player}.${pawn}`), of: same.length };
}
/** How many of the four cowries lie open for a throw that counts this much (none open counts eight). */
export const openCowries = (thrown: number) => (thrown === 8 ? 0 : Math.max(0, Math.min(4, thrown)));
