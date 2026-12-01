// R77 Gilli-Danda (generic), pure, no imports (test/gilli.test.ts). Skill only: two timing taps decide the hit; fielders run at a fixed speed.
// Tap 1 pops the gilli (higher pop = better), tap 2 strikes it (closest to the middle of the swing = cleanest). Nothing random.
export type Hit = { out: boolean; why?: 'no-pop' | 'missed' | 'caught'; range: number; angle: number; speed: number; flight: number; catcher?: number };
export const G = 9.8, FIELDERS = [16, 28, 42], RUN = 5.5;   // metres from the crease; fielders' run speed m/s
/** The meter at time t (ms): 0..1..0 every period. */
export const meter = (t: number, period = 1400) => { const p = ((t % period) + period) % period / period; return p < 0.5 ? p * 2 : 2 - p * 2; };
export function hit(pop: number, swing: number): Hit {
  const q1 = Math.max(0, Math.min(1, pop)); const q2 = 1 - Math.min(1, Math.abs(swing - 0.5) * 2);
  if (q1 < 0.15) return { out: true, why: 'no-pop', range: 0, angle: 0, speed: 0, flight: 0 };
  if (q2 < 0.1) return { out: true, why: 'missed', range: 0, angle: 0, speed: 0, flight: 0 };
  const speed = 8 + 18 * q1 * q2; const angle = (18 + 32 * q1) * (Math.PI / 180);
  const range = (speed * speed * Math.sin(2 * angle)) / G; const flight = (2 * speed * Math.sin(angle)) / G;
  const catcher = FIELDERS.findIndex(f => Math.abs(range - f) <= RUN * flight);
  return catcher >= 0 ? { out: true, why: 'caught', range, angle, speed, flight, catcher } : { out: false, range, angle, speed, flight };
}
/** Where the gilli is t seconds after the strike (metres): x along the ground, y height. */
export const flightAt = (h: Hit, t: number) => ({ x: Math.cos(h.angle) * h.speed * t, y: Math.max(0, Math.sin(h.angle) * h.speed * t - (G * t * t) / 2) });
export type Match = { scores: [number, number]; turn: 0 | 1; strike: number; outs: [number, number]; last: Hit | null; over: boolean };
export const TURNS = 3;
export const matchNew = (): Match => ({ scores: [0, 0], turn: 0, strike: 0, outs: [0, 0], last: null, over: false });
/** Each player bats until out or TURNS strikes; distance in metres is the score. */
export function record(m: Match, h: Hit): Match {
  const scores: [number, number] = [...m.scores] as any; const outs: [number, number] = [...m.outs] as any;
  if (!h.out) scores[m.turn] += Math.round(h.range); else outs[m.turn]++;
  const done = h.out || m.strike + 1 >= TURNS; const turn = done ? ((1 - m.turn) as 0 | 1) : m.turn;
  return { scores, outs, last: h, turn, strike: done ? 0 : m.strike + 1, over: done && m.turn === 1 };
}
