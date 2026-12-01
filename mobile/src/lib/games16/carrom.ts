// R77 Carrom (generic rules), pure physics + rules, no imports (test/carrom.test.ts). Board is a 1×1 square (0..1).
// Discs slide with friction, bounce off the cushions and off each other (elastic; the striker is heavier), and drop into the 4 corner pockets.
export type Disc = { id: string; kind: 'white' | 'black' | 'queen' | 'striker'; x: number; y: number; vx: number; vy: number; r: number; m: number; in: boolean };
export type Carrom = { discs: Disc[]; turn: 0 | 1; score: [number, number]; queenBy: 0 | 1 | null; queenPending: 0 | 1 | null; winner: 0 | 1 | null; msg: string; fouls: [number, number] };
export const COIN = 0.032, STRIKER = 0.042, POCKET = 0.055, FRICTION = 1.1, WALL = 0.03;   // FRICTION: speed lost per second (board units/s²)
export const OWN = ['white', 'black'] as const;   // player 0 plays white, player 1 black
const POCKETS: [number, number][] = [[WALL, WALL], [1 - WALL, WALL], [WALL, 1 - WALL], [1 - WALL, 1 - WALL]];
/** Base line y for each player (player 0 at the bottom). */
export const BASE = [0.86, 0.14] as const;

export function carromNew(): Carrom {
  const d: Disc[] = []; const c = 0.5; const add = (id: string, kind: Disc['kind'], x: number, y: number) => d.push({ id, kind, x, y, vx: 0, vy: 0, r: kind === 'striker' ? STRIKER : COIN, m: kind === 'striker' ? 1.6 : 1, in: false });
  add('q', 'queen', c, c);
  for (let i = 0; i < 6; i++) { const a = (Math.PI / 3) * i; add(`r${i}`, i % 2 ? 'black' : 'white', c + Math.cos(a) * COIN * 2.05, c + Math.sin(a) * COIN * 2.05); }
  for (let i = 0; i < 12; i++) { const a = (Math.PI / 6) * i + Math.PI / 12; add(`o${i}`, i % 2 ? 'white' : 'black', c + Math.cos(a) * COIN * 4.0, c + Math.sin(a) * COIN * 4.0); }
  add('s', 'striker', 0.5, BASE[0]);
  return { discs: d, turn: 0, score: [0, 0], queenBy: null, queenPending: null, winner: null, msg: '', fouls: [0, 0] };
}
export const moving = (s: Carrom) => s.discs.some(d => !d.in && (Math.abs(d.vx) > 1e-4 || Math.abs(d.vy) > 1e-4));
/** Place the striker on the current player's base line (x clamped inside the line, never overlapping a coin). */
export function placeStriker(s: Carrom, x: number): Carrom {
  const nx = Math.max(0.2, Math.min(0.8, x)); const y = BASE[s.turn];
  const clash = s.discs.some(d => d.kind !== 'striker' && !d.in && Math.hypot(d.x - nx, d.y - y) < d.r + STRIKER);
  return clash ? s : { ...s, discs: s.discs.map(d => (d.kind === 'striker' ? { ...d, x: nx, y, vx: 0, vy: 0, in: false } : d)) };
}
/** Flick: angle in radians, power 0..1 (max speed 2.6 board/s). Shooting backwards off your own line is not allowed. */
export function shoot(s: Carrom, angle: number, power: number): Carrom {
  const p = Math.max(0, Math.min(1, power)); const sp = 0.4 + p * 2.2; const vy = Math.sin(angle) * sp;
  if (s.turn === 0 ? vy > 0.05 : vy < -0.05) return s;
  return { ...s, msg: '', discs: s.discs.map(d => (d.kind === 'striker' ? { ...d, vx: Math.cos(angle) * sp, vy } : d)) };
}
/** Advance the physics by dt seconds (call with small steps). Returns the discs that fell in during this step. */
export function step(s: Carrom, dt: number): { s: Carrom; fell: Disc[] } {
  const ds = s.discs.map(d => ({ ...d })); const fell: Disc[] = [];
  for (const d of ds) { if (d.in) continue; d.x += d.vx * dt; d.y += d.vy * dt; const sp = Math.hypot(d.vx, d.vy);
    if (sp > 0) { const k = Math.max(0, sp - FRICTION * dt) / sp; d.vx *= k; d.vy *= k; if (Math.hypot(d.vx, d.vy) < 0.01) { d.vx = 0; d.vy = 0; } }
    if (d.x < WALL + d.r) { d.x = WALL + d.r; d.vx = Math.abs(d.vx) * 0.8; } if (d.x > 1 - WALL - d.r) { d.x = 1 - WALL - d.r; d.vx = -Math.abs(d.vx) * 0.8; }
    if (d.y < WALL + d.r) { d.y = WALL + d.r; d.vy = Math.abs(d.vy) * 0.8; } if (d.y > 1 - WALL - d.r) { d.y = 1 - WALL - d.r; d.vy = -Math.abs(d.vy) * 0.8; } }
  for (let i = 0; i < ds.length; i++) for (let j = i + 1; j < ds.length; j++) { const a = ds[i], b = ds[j]; if (a.in || b.in) continue;
    const dx = b.x - a.x, dy = b.y - a.y; const dist = Math.hypot(dx, dy); const min = a.r + b.r; if (dist === 0 || dist >= min) continue;
    const nx = dx / dist, ny = dy / dist; const over = (min - dist) / 2; a.x -= nx * over; a.y -= ny * over; b.x += nx * over; b.y += ny * over;
    const rel = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny; if (rel <= 0) continue;
    const imp = (2 * rel) / (a.m + b.m) * 0.95; a.vx -= imp * b.m * nx; a.vy -= imp * b.m * ny; b.vx += imp * a.m * nx; b.vy += imp * a.m * ny; }
  for (const d of ds) if (!d.in && POCKETS.some(([px, py]) => Math.hypot(d.x - px, d.y - py) < POCKET)) { d.in = true; d.vx = 0; d.vy = 0; fell.push(d); }
  return { s: { ...s, discs: ds }, fell };
}
/** After every disc stopped: apply the rules to what fell during the shot, then set up the next turn. */
export function settle(s: Carrom, fell: Disc[]): Carrom {
  const me = s.turn, mine = OWN[me]; const ds = s.discs.map(d => ({ ...d })); const score: [number, number] = [...s.score] as any; let msg = ''; let again = false;
  let queenBy = s.queenBy, queenPending = s.queenPending; const fouls: [number, number] = [...s.fouls] as any;
  const own = fell.filter(d => d.kind === mine), striker = fell.some(d => d.kind === 'striker'), queen = fell.some(d => d.kind === 'queen');
  const back = (kind: Disc['kind']) => { const d = ds.find(x => x.kind === kind && x.in); if (d) { d.in = false; d.x = 0.5; d.y = 0.5; d.vx = 0; d.vy = 0; } };
  if (striker) { msg = 'Foul: the striker fell in. One of your coins comes back.'; fouls[me]++; if (score[me] > 0) { score[me]--; back(mine); } }
  else { score[me] += own.length; if (own.length) { again = true; msg = `${own.length} in!`; } }
  if (queenPending === me) { if (own.length && !striker) { queenBy = me; msg = 'Queen covered!'; } else { back('queen'); msg = msg || 'Queen not covered: she goes back.'; } queenPending = null; }
  if (queen && !striker) { queenPending = me; again = true; msg = 'Queen in. Cover her with your next coin.'; if (own.length) { queenBy = me; queenPending = null; msg = 'Queen in and covered!'; } }
  else if (queen && striker) back('queen');
  const left = (k: string) => ds.filter(d => d.kind === k && !d.in).length;
  let winner: 0 | 1 | null = null; for (const p of [0, 1] as const) if (!left(OWN[p]) && queenBy != null) winner = p;
  if (winner == null && !left(OWN[me]) && queenBy == null) { back(mine); score[me]--; msg = 'The queen must be covered before your last coin.'; }
  const turn = (winner != null || again ? me : ((1 - me) as 0 | 1));
  const st = ds.find(d => d.kind === 'striker')!; st.in = false; st.y = BASE[turn]; st.vx = 0; st.vy = 0;
  const free = (x: number) => !ds.some(d => d.kind !== 'striker' && !d.in && Math.hypot(d.x - x, d.y - st.y) < d.r + STRIKER);
  st.x = [0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8].find(free) ?? 0.5;   // never placed on top of a coin
  return { ...s, discs: ds, score, queenBy, queenPending, winner, msg, turn, fouls };
}
/** Run a whole shot without drawing (Reduce Motion and tests): steps until everything stops, then the rules. */
export function playOut(s: Carrom, maxSteps = 4000): Carrom {
  let cur = s; const fell: Disc[] = []; for (let i = 0; i < maxSteps && moving(cur); i++) { const r = step(cur, 1 / 120); cur = r.s; fell.push(...r.fell); }
  return settle(cur, fell);
}
