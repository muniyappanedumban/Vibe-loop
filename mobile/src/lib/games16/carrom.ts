// R77 Carrom (generic rules), pure physics + rules, no imports (test/carrom.test.ts). Board is a 1×1 square (0..1).
// Discs slide with friction, bounce off the cushions and off each other (elastic; the striker is heavier), and drop into the 4 corner pockets.
export type Disc = { id: string; kind: 'white' | 'black' | 'queen' | 'striker'; x: number; y: number; vx: number; vy: number; r: number; m: number; in: boolean };
export type Carrom = { discs: Disc[]; turn: 0 | 1; score: [number, number]; queenBy: 0 | 1 | null; queenPending: 0 | 1 | null; winner: 0 | 1 | null; msg: string; fouls: [number, number] };
export const COIN = 0.032, STRIKER = 0.042, POCKET = 0.055, FRICTION = 1.1, WALL = 0.03;   // FRICTION: speed lost per second (board units/s²)
export const OWN = ['white', 'black'] as const;   // player 0 plays white, player 1 black
const HOLE = WALL + 0.035;   // a pocket's middle; at the very corner the striker could never fall in, and coins hardly ever
export const POCKETS: [number, number][] = [[HOLE, HOLE], [1 - HOLE, HOLE], [HOLE, 1 - HOLE], [1 - HOLE, 1 - HOLE]];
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
/** The next free place that way: at least 0.05 along, and past any coin lying on the line. Nothing free: it stays. */
export function moveStriker(s: Carrom, dir: 1 | -1): Carrom {
  const from = s.discs.find(d => d.kind === 'striker')!.x;
  for (let k = 5; k <= 60; k++) { const x = from + dir * k * 0.01; const n = placeStriker(s, x); if (n !== s) return n; if (x <= 0.2 || x >= 0.8) break; }
  return s;
}
/** Flick: angle in radians, power 0..1 (max speed 2.6 board/s). Shooting backwards off your own line is not allowed. */
export function shoot(s: Carrom, angle: number, power: number): Carrom {
  const p = Math.max(0, Math.min(1, power)); const sp = 0.4 + p * 2.2; const vy = Math.sin(angle) * sp;
  if (s.turn === 0 ? vy > 0.05 : vy < -0.05) return s;
  return { ...s, msg: '', discs: s.discs.map(d => (d.kind === 'striker' ? { ...d, vx: Math.cos(angle) * sp, vy } : d)) };
}
/** Advance the physics by dt seconds (call with small steps). Returns the discs that fell in during this step. The server plays the same steps (backend game_rules/carrom.py). */
export function step(s: Carrom, dt: number): { s: Carrom; fell: Disc[] } {
  const ds = s.discs.map(d => ({ ...d })); const fell: Disc[] = []; const len = (x: number, y: number) => Math.sqrt(x * x + y * y);   // not hypot: it must give the server's exact numbers
  for (const d of ds) { if (d.in) continue; d.x += d.vx * dt; d.y += d.vy * dt; const sp = len(d.vx, d.vy);
    if (sp > 0) { const k = Math.max(0, sp - FRICTION * dt) / sp; d.vx *= k; d.vy *= k; if (len(d.vx, d.vy) < 0.01) { d.vx = 0; d.vy = 0; } }
    if (d.x < WALL + d.r) { d.x = WALL + d.r; d.vx = Math.abs(d.vx) * 0.8; } if (d.x > 1 - WALL - d.r) { d.x = 1 - WALL - d.r; d.vx = -Math.abs(d.vx) * 0.8; }
    if (d.y < WALL + d.r) { d.y = WALL + d.r; d.vy = Math.abs(d.vy) * 0.8; } if (d.y > 1 - WALL - d.r) { d.y = 1 - WALL - d.r; d.vy = -Math.abs(d.vy) * 0.8; } }
  for (let i = 0; i < ds.length; i++) for (let j = i + 1; j < ds.length; j++) { const a = ds[i], b = ds[j]; if (a.in || b.in || !(a.vx || a.vy || b.vx || b.vy)) continue;
    const dx = b.x - a.x, dy = b.y - a.y; const dist = len(dx, dy); const min = a.r + b.r; if (dist === 0 || dist >= min) continue;
    const nx = dx / dist, ny = dy / dist; const over = (min - dist) / 2; a.x -= nx * over; a.y -= ny * over; b.x += nx * over; b.y += ny * over;
    const rel = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny; if (rel <= 0) continue;
    const imp = (2 * rel) / (a.m + b.m) * 0.95; a.vx -= imp * b.m * nx; a.vy -= imp * b.m * ny; b.vx += imp * a.m * nx; b.vy += imp * a.m * ny; }
  for (const d of ds) if (!d.in && POCKETS.some(([px, py]) => len(d.x - px, d.y - py) < POCKET)) { d.in = true; d.vx = 0; d.vy = 0; fell.push(d); }
  return { s: { ...s, discs: ds }, fell };
}
const around = (n: number, off: number, far: number): [number, number][] => Array.from({ length: n }, (_, i) => { const a = (2 * Math.PI / n) * i + off; return [0.5 + Math.cos(a) * COIN * far, 0.5 + Math.sin(a) * COIN * far]; });
const SPOTS: [number, number][] = [[0.5, 0.5], ...around(6, 0, 2.05), ...around(12, Math.PI / 12, 4)];   // a coin that comes back takes the first free place
/** What happened in a shot, in words. The codes are the server's. */
export const CARROM_SAY: Record<string, string> = { striker: 'Foul: the striker fell in. One coin comes back.', theirs_last: "Foul: that was the other side's last coin. It comes back.", covered: 'Queen covered!',
  queen_back: 'Queen not covered: she goes back.', queen_in: 'Queen in. Cover her with your next coin.', queen_first: 'The queen must be covered before your last coin.' };
/** After every disc stopped: apply the rules to what fell during the shot, then set up the next turn. The same rules as settle() in carrom.py. */
export function settle(s: Carrom, fell: Disc[]): Carrom {
  const me = s.turn, mine = OWN[me], theirs = OWN[1 - me]; const ds = s.discs.map(d => ({ ...d })); const note: string[] = [];
  let queenBy = s.queenBy, queenPending = s.queenPending; const fouls: [number, number] = [...s.fouls] as any;
  const left = (k: string) => ds.filter(d => d.kind === k && !d.in).length; const at = (x: number, y: number, r: number) => ds.some(d => d.kind !== 'striker' && !d.in && Math.hypot(d.x - x, d.y - y) < d.r + r);
  const back = (kind: Disc['kind']) => { const d = ds.find(x => x.kind === kind && x.in); if (d) { [d.x, d.y] = SPOTS.find(([x, y]) => !at(x, y, COIN)) ?? [0.5, 0.5]; d.in = false; d.vx = 0; d.vy = 0; } };
  const own = fell.filter(d => d.kind === mine).length, queen = fell.some(d => d.kind === 'queen'); let foul = fell.some(d => d.kind === 'striker');
  if (foul) note.push('striker');
  if (!left(theirs)) { back(theirs); foul = true; note.push('theirs_last'); }
  if (foul) { back(mine); fouls[me]++; }
  if (queenPending === me) { if (own && !foul) { queenBy = me; note.push('covered'); } else { back('queen'); note.push('queen_back'); } queenPending = null; }
  if (queen) { if (foul) { back('queen'); note.push('queen_back'); } else if (own) { queenBy = me; note.push('covered'); } else { queenPending = me; note.push('queen_in'); } }
  if (!left(mine) && queenBy == null) { back(mine); note.push('queen_first'); }
  const winner = left(mine) ? null : me; const turn = winner != null || (own && !foul) || queenPending === me ? me : ((1 - me) as 0 | 1);
  const st = ds.find(d => d.kind === 'striker')!; st.in = false; st.y = BASE[turn]; st.vx = 0; st.vy = 0;
  st.x = [0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.2, 0.8].find(x => !at(x, st.y, STRIKER)) ?? 0.5;   // never placed on top of a coin
  return { ...s, discs: ds, score: [9 - left('white'), 9 - left('black')], queenBy, queenPending, winner, msg: note.length ? CARROM_SAY[note[note.length - 1]] : own ? `${own} in!` : '', turn, fouls };
}
/** Run a whole shot without drawing (Reduce Motion and tests): steps until everything stops, then the rules. */
export function playOut(s: Carrom, maxSteps = 4000): Carrom {
  let cur = s; const fell: Disc[] = []; for (let i = 0; i < maxSteps && moving(cur); i++) { const r = step(cur, 1 / 120); cur = r.s; fell.push(...r.fell); }
  return settle(cur, fell);
}

// ---- played between phones: the server plays the shot (backend game_rules/carrom.py); this board shows it
export type CarromShot = { by: string; x: number; angle: number; power: number; fell: string[]; note: string[] };
export type CarromServer = { players: string[]; discs: { id: string; kind: Disc['kind']; x: number; y: number; in: boolean }[]; turn: string | null; queen: string | null; pending: string | null; fouls: number; log_n?: number; log?: CarromShot[]; result?: { winner?: string | null } | null };
export function carromFrom(v: CarromServer): Carrom {
  const seat = (id?: string | null) => (id && v.players.includes(id) ? (v.players.indexOf(id) as 0 | 1) : null); const l = v.log?.[v.log.length - 1]; const n = l?.note?.[l.note.length - 1];
  const discs = v.discs.map(d => ({ ...d, vx: 0, vy: 0, r: d.kind === 'striker' ? STRIKER : COIN, m: d.kind === 'striker' ? 1.6 : 1 })); const gone = (k: string) => discs.filter(d => d.kind === k && d.in).length;
  return { discs, turn: seat(v.turn) ?? seat(v.result?.winner) ?? 0, score: [gone('white'), gone('black')], queenBy: seat(v.queen), queenPending: seat(v.pending), winner: seat(v.result?.winner), msg: n ? CARROM_SAY[n] ?? '' : l?.fell.length ? `${l.fell.length} in!` : '', fouls: [v.fouls, 0] };
}
/** The board at the moment the last shot leaves: shown on both phones before the server's result. */
export function replay(before: Carrom, seat: 0 | 1, l: CarromShot): Carrom {
  return shoot({ ...before, turn: seat, discs: before.discs.map(d => (d.kind === 'striker' ? { ...d, x: l.x, y: BASE[seat], in: false } : d)) }, l.angle, l.power);
}
