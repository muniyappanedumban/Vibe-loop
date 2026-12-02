// R51 skill games on one timing meter (plain Views, no physics engine, no canvas): a marker sweeps 0→100→0; the tap position
// decides the throw. Each game turns that into its own rule. Deterministic from the tap, so it is fair and testable.
export type SkillId = 'gillidanda' | 'lattu' | 'paperplane' | 'fivestones' | 'nondi' | 'kancha' | 'carromtarget' | 'pocketcarrom' | 'paperboat';
export type Skill = { id: SkillId; round: number; rounds: number; score: number[]; turn: number; players: number; log: string[]; over: boolean };
export const SKILL: Record<SkillId, { name: string; rounds: number; target: [number, number]; verb: string }> = {
  gillidanda: { name: 'Gilli Danda', rounds: 3, target: [45, 55], verb: 'Hit' }, lattu: { name: 'Lattu Spin', rounds: 3, target: [40, 60], verb: 'Throw' },
  paperplane: { name: 'Paper Plane Throw', rounds: 3, target: [55, 70], verb: 'Throw' }, fivestones: { name: 'Five Stones', rounds: 5, target: [42, 58], verb: 'Catch' },
  nondi: { name: 'Nondi Hop', rounds: 8, target: [38, 62], verb: 'Hop' }, kancha: { name: 'Kancha Clash', rounds: 5, target: [46, 54], verb: 'Shoot' },
  carromtarget: { name: 'Carrom Target', rounds: 6, target: [47, 53], verb: 'Strike' }, pocketcarrom: { name: 'Pocket Carrom', rounds: 9, target: [44, 56], verb: 'Strike' },
  paperboat: { name: 'Paper Boat Race', rounds: 6, target: [35, 65], verb: 'Steer' } };
export const skNew = (id: SkillId, players = 1): Skill => ({ id, round: 0, rounds: SKILL[id].rounds, score: Array(players).fill(0), turn: 0, players, log: [], over: false });
/** How close the tap is to the centre of the target band: 1 (perfect) … 0 (outside). */
export function accuracy(id: SkillId, pos: number): number { const [a, b] = SKILL[id].target; const c = (a + b) / 2, half = (b - a) / 2; const d = Math.abs(Math.max(0, Math.min(100, pos)) - c); return d > half ? 0 : Math.round((1 - d / half) * 100) / 100; }
/** Points for one tap, by game. */
export function points(id: SkillId, acc: number): number {
  switch (id) {
    case 'gillidanda': return Math.round(acc * 40);            // metres the gilli flies
    case 'lattu': return Math.round(acc * 20);                 // seconds it spins
    case 'paperplane': return Math.round(acc * 30) + (acc >= 0.8 ? 10 : 0);   // distance + ring bonus
    case 'fivestones': case 'nondi': return acc > 0 ? 1 : 0;   // a clean catch / hop counts; a miss ends the turn
    case 'kancha': return acc >= 0.5 ? 1 : 0;                  // marble won
    case 'carromtarget': return acc >= 0.6 ? 1 : 0;            // target coin pocketed
    case 'pocketcarrom': return acc >= 0.9 ? 50 : acc >= 0.5 ? 20 : acc > 0 ? 10 : 0;   // queen / black / white
    case 'paperboat': return acc > 0 ? Math.round(acc * 10) : -5;   // a hit stone costs time
  }
}
export function skTap(s: Skill, pos: number): Skill {
  if (s.over) return s; const acc = accuracy(s.id, pos); const p = points(s.id, acc); const score = [...s.score]; score[s.turn] = Math.max(0, score[s.turn] + p);
  const missEnds = (s.id === 'fivestones' || s.id === 'nondi') && acc === 0;
  const nextTurn = (s.turn + 1) % s.players; const round = nextTurn === 0 || missEnds && s.players === 1 ? s.round + 1 : s.round;
  const over = missEnds && s.players === 1 ? true : round >= s.rounds;
  return { ...s, score, turn: nextTurn, round, over, log: [...s.log, `${SKILL[s.id].verb} ${Math.round(acc * 100)}% → ${p >= 0 ? '+' : ''}${p}`].slice(-8) };
}
/** The marker position at a time (a triangle wave over 1.6 s). */
export const meterAt = (ms: number, period = 1600) => { const t = (ms % period) / period; return Math.round((t < 0.5 ? t * 2 : 2 - t * 2) * 100); };
