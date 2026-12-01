// R77/R79 Cricket batting (generic), pure, no imports (test/cricket.test.ts). Always the hardest level (owner R79): fast bowling, every line.
// Skill only: the delivery sequence is fixed (no dice); the result comes from how close the tap is to the ball's arrival.
export type Line = 'off' | 'middle' | 'leg' | 'wide';
export type Length = 'full' | 'good' | 'short';
export type Ball = { n: number; speed: number; line: Line; length: Length; arriveMs: number };
export type Shot = { runs: number; out: boolean; how?: 'bowled' | 'caught' | 'lbw'; kind: 'six' | 'four' | 'drive' | 'single' | 'edge' | 'dot' | 'miss'; dir: number; quality: 'perfect' | 'good' | 'edge' | 'miss' };
export const PITCH_M = 20;
const LINES: Line[] = ['off', 'middle', 'off', 'leg', 'wide', 'middle', 'off', 'leg', 'middle', 'off', 'wide', 'leg'];
const LENGTHS: Length[] = ['good', 'full', 'short', 'good', 'good', 'full', 'short', 'good', 'full', 'good', 'short', 'full'];
/** Delivery n (0-based): fast (34–40 m/s, about 122–144 km/h), line and length from a fixed pattern. */
export function delivery(n: number): Ball {
  const speed = 34 + ((n * 7) % 7); const line = LINES[n % LINES.length], length = LENGTHS[(n * 5) % LENGTHS.length];
  const extra = length === 'short' ? 60 : length === 'full' ? -30 : 0;   // a short ball sits up a little later
  return { n, speed, line, length, arriveMs: Math.round((PITCH_M / speed) * 1000) + extra };
}
/** tapMs: when the batter tapped, from the release. No tap = null. dir: −1 leg side … +1 off side. */
export function play(b: Ball, tapMs: number | null): Shot {
  const onStumps = b.line !== 'wide';
  if (tapMs == null) return onStumps ? { runs: 0, out: true, how: b.length === 'full' ? 'lbw' : 'bowled', kind: 'miss', dir: 0, quality: 'miss' } : { runs: 0, out: false, kind: 'dot', dir: 0, quality: 'miss' };
  const d = tapMs - b.arriveMs; const a = Math.abs(d); const dir = Math.max(-1, Math.min(1, d / 120 + (b.line === 'leg' ? -0.3 : b.line === 'off' || b.line === 'wide' ? 0.3 : 0)));
  if (a <= 25) return b.length === 'full' ? { runs: 4, out: false, kind: 'four', dir, quality: 'perfect' } : { runs: 6, out: false, kind: 'six', dir, quality: 'perfect' };
  if (a <= 60) return b.line === 'middle' ? { runs: 4, out: false, kind: 'four', dir, quality: 'good' } : { runs: 2, out: false, kind: 'drive', dir, quality: 'good' };
  if (a <= 110) return d > 0 && (b.line === 'off' || b.line === 'wide') ? { runs: 0, out: true, how: 'caught', kind: 'edge', dir: 0.9, quality: 'edge' } : { runs: 1, out: false, kind: 'single', dir, quality: 'edge' };
  return onStumps ? { runs: 0, out: true, how: d < 0 ? 'bowled' : b.length === 'full' ? 'lbw' : 'bowled', kind: 'miss', dir: 0, quality: 'miss' } : { runs: 0, out: false, kind: 'dot', dir: 0, quality: 'miss' };
}
export const OVERS = 2, WICKETS = 3;
export type Innings = { runs: number; wkts: number; balls: number; log: Shot[] };
export type Match = { inn: [Innings, Innings]; batting: 0 | 1; over: boolean; winner: 0 | 1 | null; tie: boolean };
const inn0 = (): Innings => ({ runs: 0, wkts: 0, balls: 0, log: [] });
export const matchNew = (): Match => ({ inn: [inn0(), inn0()], batting: 0, over: false, winner: null, tie: false });
export const ballNo = (m: Match) => m.inn[m.batting].balls + m.batting * OVERS * 6;   // the second innings faces different balls
export function record(m: Match, s: Shot): Match {
  if (m.over) return m; const inn: [Innings, Innings] = [{ ...m.inn[0] }, { ...m.inn[1] }]; const i = inn[m.batting];
  i.runs += s.runs; i.wkts += s.out ? 1 : 0; i.balls += 1; i.log = [...i.log, s];
  const done = i.wkts >= WICKETS || i.balls >= OVERS * 6 || (m.batting === 1 && i.runs > inn[0].runs);
  if (!done) return { ...m, inn };
  if (m.batting === 0) return { ...m, inn, batting: 1 };
  const a = inn[0].runs, b = inn[1].runs; return { ...m, inn, over: true, winner: a === b ? null : b > a ? 1 : 0, tie: a === b };
}
export const overs = (balls: number) => `${Math.floor(balls / 6)}.${balls % 6}`;
