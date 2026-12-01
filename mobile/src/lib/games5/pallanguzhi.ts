// Pallanguzhi (R51): 14 pits (0–6 player 0, 7–13 player 1), 5 seeds each. Sow anticlockwise from the next pit; when the
// last seed falls and the following pit is empty, you capture the pit after that and your turn ends. A pit that reaches 4 is captured by its owner side's sower.
export type PZ = { pits: number[]; store: [number, number]; turn: 0 | 1; over: boolean };
export const pzNew = (): PZ => ({ pits: Array(14).fill(5), store: [0, 0], turn: 0, over: false });
export const pzMine = (s: PZ, i: number) => (s.turn === 0 ? i >= 0 && i <= 6 : i >= 7 && i <= 13);
export function pzMove(s: PZ, start: number): PZ {
  if (s.over || !pzMine(s, start) || s.pits[start] === 0) return s;
  const pits = [...s.pits]; const store: [number, number] = [...s.store] as any; let i = start; let hand = pits[i]; pits[i] = 0;
  for (let guard = 0; guard < 200; guard++) {
    while (hand > 0) { i = (i + 1) % 14; pits[i]++; hand--; if (pits[i] === 4) { store[s.turn] += 4; pits[i] = 0; } }
    const next = (i + 1) % 14;
    if (pits[next] > 0) { i = next; hand = pits[i]; pits[i] = 0; continue; }   // keep sowing from the next pit
    const take = (next + 1) % 14; store[s.turn] += pits[take]; pits[take] = 0; break;
  }
  const side = (p: 0 | 1) => pits.slice(p * 7, p * 7 + 7).reduce((a, b) => a + b, 0);
  const turn: 0 | 1 = s.turn === 0 ? 1 : 0; const over = side(turn) === 0;
  if (over) { store[0] += side(0); store[1] += side(1); for (let k = 0; k < 14; k++) pits[k] = 0; }
  return { pits, store, turn, over };
}
export const pzTotal = (s: PZ) => s.pits.reduce((a, b) => a + b, 0) + s.store[0] + s.store[1];
