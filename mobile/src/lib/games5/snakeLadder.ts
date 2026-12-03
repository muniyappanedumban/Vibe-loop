// Snakes & Ladders (R51): 1–100; exact 100 wins; a roll past 100 stays put. Our own board layout.
export const JUMPS: Record<number, number> = { 4: 25, 13: 46, 33: 49, 42: 63, 50: 69, 62: 81, 74: 92, 27: 5, 40: 3, 43: 18, 54: 31, 66: 45, 76: 58, 89: 53, 99: 41 };
export type SL = { pos: number[]; turn: number; winner: number | null; last?: { roll: number; from: number; to: number } };
export const slNew = (players = 2): SL => ({ pos: Array(players).fill(0), turn: 0, winner: null });
export function slMove(s: SL, roll: number): SL {
  if (s.winner != null || roll < 1 || roll > 6 || !Number.isInteger(roll)) return s;
  const from = s.pos[s.turn]; let to = from + roll; if (to > 100) to = from; to = JUMPS[to] ?? to;
  const pos = [...s.pos]; pos[s.turn] = to;
  return { pos, winner: to === 100 ? s.turn : null, turn: to === 100 || roll === 6 ? s.turn : (s.turn + 1) % s.pos.length, last: { roll, from, to } };
}

// ---- played between phones: the server's state (backend game_rules/mokshapatam.py), which has the same board
export type SLServer = { players: string[]; pos: Record<string, number>; turn: string | null; log_n?: number; log?: { by: string; roll: number; from: number; to: number }[]; result?: { winner?: string | null } | null };
export function slFrom(v: SLServer): SL {
  const l = v.log?.[v.log.length - 1], w = v.result?.winner;
  return { pos: v.players.map(p => v.pos[p] ?? 0), turn: Math.max(0, v.players.indexOf(v.turn ?? w ?? '')), winner: w ? v.players.indexOf(w) : null, ...(l ? { last: { roll: l.roll, from: l.from, to: l.to } } : {}) };
}
