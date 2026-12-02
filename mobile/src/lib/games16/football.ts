// R77/R79 Football: penalty shoot-out (generic rules), pure, no imports (test/football.test.ts). The keeper is the computer at the hardest
// setting (owner R79) and never guesses at random: it reads slow shots and covers the middle; only well-placed, well-struck shots beat it.
export type Zone = { col: 0 | 1 | 2; row: 0 | 1 | 2 };   // col 0 left … 2 right, row 0 top … 2 bottom (as the shooter sees the goal)
export type Result = 'goal' | 'saved' | 'over' | 'post';
export type Kick = { zone: Zone; power: number; result: Result; dive: Zone };
/** The keeper's dive: towards the ball when it can read it (slower shots), else stays tall in the middle. */
export function keeper(z: Zone, power: number): Zone {
  if (power < 0.55) return z;                                  // a soft shot is read every time
  if (z.col === 1) return { col: 1, row: z.row };              // the middle is always covered
  if (power < 0.8) return { col: z.col, row: z.row === 0 ? 1 : z.row };   // dives the right way but can't reach the top corner
  return { col: 1, row: 1 };                                   // too fast to read: holds the middle
}
export function kick(zone: Zone, power: number): Kick {
  const p = Math.max(0, Math.min(1, power)); const corner = zone.col !== 1 && zone.row !== 1;
  if (zone.row === 0 && p > 0.92) return { zone, power: p, result: 'over', dive: keeper(zone, p) };
  if (corner && p > 0.97) return { zone, power: p, result: 'post', dive: keeper(zone, p) };
  const dive = keeper(zone, p); const saved = dive.col === zone.col && dive.row === zone.row;
  return { zone, power: p, result: saved ? 'saved' : 'goal', dive };
}
export type Shootout = { kicks: [Kick[], Kick[]]; turn: 0 | 1; winner: 0 | 1 | null };
export const shootoutNew = (): Shootout => ({ kicks: [[], []], turn: 0, winner: null });
export const goals = (ks: Kick[]) => ks.filter(k => k.result === 'goal').length;
/** Five each, then sudden death in pairs; it ends as soon as one side can't catch up. */
export function take(s: Shootout, k: Kick): Shootout {
  if (s.winner != null) return s; const kicks: [Kick[], Kick[]] = [[...s.kicks[0]], [...s.kicks[1]]]; kicks[s.turn].push(k);
  const [a, b] = [goals(kicks[0]), goals(kicks[1])], [na, nb] = [kicks[0].length, kicks[1].length];
  let winner: 0 | 1 | null = null;
  if (na <= 5 && nb <= 5) { if (a > b + (5 - nb)) winner = 0; else if (b > a + (5 - na)) winner = 1; }
  if (winner == null && na === nb && na >= 5 && a !== b) winner = a > b ? 0 : 1;
  return { kicks, turn: (1 - s.turn) as 0 | 1, winner };
}
