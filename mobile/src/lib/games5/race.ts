// Ashta Chamma (5×5) and Chowka Bara (7×7) — a race round the outer squares then inward to the centre. Cowrie throw counts:
// faces up 1–4 move that many; 0 faces up = 8 (Ashta) / 8; a 4 or 8 gives another throw. Landing on an opponent outside a
// safe square sends them home. The path is a simple spiral list of squares, the same for every player from their own start.
export type RaceId = 'ashtachamma' | 'chowkabara';
export const RACE: Record<RaceId, { name: string; len: number; safe: number[] }> = {
  ashtachamma: { name: 'Ashta Chamma', len: 24, safe: [0, 4, 8, 12, 16, 20] }, chowkabara: { name: 'Chowka Bara', len: 32, safe: [0, 6, 12, 18, 24] } };
export type Race = { id: RaceId; players: number; pawns: number[][]; turn: number; winner: number | null; extra: boolean };
export const raceNew = (id: RaceId, players = 2): Race => ({ id, players, pawns: Array.from({ length: players }, () => [-1, -1, -1, -1]), turn: 0, winner: null, extra: false });
export const throwValue = (facesUp: number) => (facesUp === 0 ? 8 : Math.max(1, Math.min(4, facesUp)));
/** Board square of a pawn for collisions: each player starts a quarter round later. */
const square = (r: Race, p: number, step: number) => (step < 0 || step >= RACE[r.id].len ? -1 : (step + p * (RACE[r.id].len / r.players)) % RACE[r.id].len);
export function raceMove(r: Race, pawn: number, throwN: number): Race {
  if (r.winner != null) return r; const len = RACE[r.id].len; const cur = r.pawns[r.turn][pawn];
  if (cur >= len) return r;                                   // already home
  if (cur < 0 && throwN !== 4 && throwN !== 8) return { ...r, turn: (r.turn + 1) % r.players };   // enter only on 4 or 8
  const to = cur < 0 ? 0 : cur + throwN; if (to > len) return r;   // must land exactly home
  const pawns = r.pawns.map(x => [...x]); pawns[r.turn][pawn] = to;
  const sq = square(r, r.turn, to);
  if (sq >= 0 && !RACE[r.id].safe.includes(sq)) pawns.forEach((ps, o) => { if (o !== r.turn) ps.forEach((st, k) => { if (square(r, o, st) === sq) ps[k] = -1; }); });
  const winner = pawns[r.turn].every(x => x >= len) ? r.turn : null; const again = throwN === 4 || throwN === 8;
  return { ...r, pawns, winner, extra: again, turn: winner != null || again ? r.turn : (r.turn + 1) % r.players };
}
