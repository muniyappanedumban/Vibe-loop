// R77 Volleyball (vibeloop6): pure rules + ball flight, no imports (test/volleyball.test.ts). 2 vs 2 seen from above:
// you + a teammate (near side, y > 0.5) against two computer players (far side). Net at y = 0.5. Up to 3 touches per side:
// bump (a high pass to your side), set (a pass up near the net), spike (fast and steep over the net, only from a high ball near the net),
// or tip (a soft shot over). Rally scoring to 15, two clear (no cap). The ball must not land on your side. The computer side is fixed at
// the hardest setting and hidden from players: quick reads, accurate sets and spikes to the open court.
// Said openly to players: the computer can mis-aim slightly, like a person (a small seeded scatter), nothing else is random.
export type Who = 0 | 1;
export type Shot = 'bump' | 'set' | 'spike' | 'tip' | 'serve';
export type P = { x: number; y: number };
export type Ball = { x0: number; y0: number; tx: number; ty: number; t0: number; T: number; h: number; z0: number; side: Who; by: number; kind: Shot; over?: boolean };
export type VB = { t: number; pl: [P, P, P, P]; ball: Ball | null; touches: number; score: [number, number]; server: Who; winner: Who | null;
  msg: string; seed: number; readyAt: number; idleFrom: number; last: string | null };
// players 0 = you, 1 = teammate (side 0); 2, 3 = computer (side 1)
export const NET_Y = 0.5, NET_H = 0.55, REACH = 0.12, HIT_Z: [number, number] = [0.2, 2.6];
export const SPEED = { you: 0.6, mate: 0.6, cpu: 0.78 }, CPU_REACT = 0.18, CPU_ERR = 0.05, POINTS = 15;
const SHOTS: Record<Shot, { T: number; h: number }> = { serve: { T: 1.3, h: 2.6 }, bump: { T: 1.0, h: 2.4 }, set: { T: 0.9, h: 2.2 }, spike: { T: 0.42, h: 0.4 }, tip: { T: 0.9, h: 1.2 } };
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
const rnd = (s: VB) => { s.seed = (s.seed * 1103515245 + 12345) % 2147483648; return s.seed / 2147483648; };
const sideOf = (i: number): Who => (i < 2 ? 0 : 1);
const HOME: P[] = [{ x: 0.3, y: 0.78 }, { x: 0.7, y: 0.72 }, { x: 0.3, y: 0.22 }, { x: 0.7, y: 0.28 }];

export function vbNew(seed = 11): VB {
  return { t: 0, pl: HOME.map(p => ({ ...p })) as [P, P, P, P], ball: null, touches: 0, score: [0, 0], server: 0, winner: null,
    msg: 'Your serve.', seed, readyAt: 0, idleFrom: 0, last: null };
}

export function ballAt(s: VB) {
  const b = s.ball; if (!b) return null;
  const k = clamp((s.t - b.t0) / b.T, 0, 1);
  return { x: b.x0 + (b.tx - b.x0) * k, y: b.y0 + (b.ty - b.y0) * k, z: b.z0 * (1 - k) + 4 * b.h * k * (1 - k) };
}

export function canTouch(s: VB, i: number): boolean {
  const p = ballAt(s); const b = s.ball; if (!p || !b) return false;
  const mySide = sideOf(i) === 0 ? p.y > NET_Y : p.y < NET_Y;
  if (!mySide || b.by === i) return false;                          // the same player can't touch twice in a row
  return Math.hypot(p.x - s.pl[i].x, p.y - s.pl[i].y) <= REACH && p.z >= HIT_Z[0] && p.z <= HIT_Z[1];
}

function launch(s: VB, by: number, kind: Shot, tx: number, ty: number, fromZ: number) {
  const c = SHOTS[kind]; const side = sideOf(by);
  const same = kind === 'bump' || kind === 'set';
  s.ball = { x0: s.pl[by].x, y0: s.pl[by].y, tx: clamp(tx, -0.05, 1.05), ty, t0: s.t, T: c.T, h: kind === 'spike' ? Math.min(c.h, fromZ) : c.h, z0: fromZ,
    side: same ? side : (side === 0 ? 1 : 0), by, kind };
  s.touches = same ? s.touches + 1 : 0; s.last = kind;
  if (sideOf(by) === 0 && !same) s.readyAt = s.t + CPU_REACT;
}

/** You (player 0) play a shot. Bump/set keep it on your side (touch count), spike/tip send it over; spike needs a high ball near the net. */
export function play(s0: VB, kind: Shot, aimX = 0.5): VB {
  const s: VB = { ...s0, pl: s0.pl.map(p => ({ ...p })) as VB['pl'] };
  if (s.winner != null) return s0;
  if (!s.ball) { if (s.server !== 0) return s0; launch(s, 0, 'serve', aimX, 0.2, 1.0); s.msg = ''; return s; }
  if (!canTouch(s, 0)) { s.msg = 'Not in reach: move to the ball.'; return s; }
  const p = ballAt(s)!;
  if ((kind === 'bump' || kind === 'set') && s.touches >= 2) { s.msg = 'Third touch: send it over (spike or tip).'; return s; }
  if (kind === 'spike' && (p.z < 1.0 || s.pl[0].y > 0.66)) { s.msg = 'Spike needs a high ball close to the net.'; return s; }
  if (kind === 'bump') launch(s, 0, 'bump', s.pl[1].x, 0.6, p.z);
  else if (kind === 'set') launch(s, 0, 'set', s.pl[0].x, 0.56, p.z);
  else launch(s, 0, kind, aimX, kind === 'spike' ? 0.12 : 0.3, p.z);
  s.msg = ''; return s;
}

function point(s: VB, to: Who, why: string) {
  s.score = [...s.score] as [number, number]; s.score[to] += 1; s.ball = null; s.server = to; s.touches = 0; s.idleFrom = s.t;
  const [a, b] = s.score; if ((a >= POINTS || b >= POINTS) && Math.abs(a - b) >= 2) s.winner = a > b ? 0 : 1;
  s.pl = HOME.map(p => ({ ...p })) as VB['pl'];
  s.msg = s.winner != null ? (s.winner === 0 ? 'You win the match!' : 'The computer team wins.') : `${why} ${to === 0 ? 'Your point.' : 'Their point.'}`;
}

function moveTo(s: VB, i: number, gx: number, gy: number, sp: number, dt: number) {
  const p = s.pl[i]; const dx = gx - p.x, dy = gy - p.y, d = Math.hypot(dx, dy), m = Math.min(d, sp * dt);
  if (d > 1e-6) { p.x += dx / d * m; p.y += dy / d * m; }
  const side = sideOf(i); p.y = side === 0 ? clamp(p.y, NET_Y + 0.04, 0.99) : clamp(p.y, 0.01, NET_Y - 0.04); p.x = clamp(p.x, 0.01, 0.99);
}

/** Advance time. move/fwd steer you (player 0). Your teammate and both computer players move by themselves. */
export function step(s0: VB, dt: number, move = 0, fwd = 0): VB {
  const s: VB = { ...s0, pl: s0.pl.map(p => ({ ...p })) as VB['pl'] };
  if (s.winner != null) return s0;
  s.t += dt;
  moveTo(s, 0, s.pl[0].x + move, s.pl[0].y + fwd, SPEED.you, dt);
  if (!s.ball) {
    if (s.server === 0 && s.t - s.idleFrom > 4) launch(s, 0, 'serve', 0.5, 0.2, 1.0);
    if (s.server === 1) launch(s, 2, 'serve', s.pl[0].x < 0.5 ? 0.9 : 0.1, 0.85, 1.0);
    return s;
  }
  const b = s.ball, p = ballAt(s)!;
  // teammate: goes to the landing spot on our side and bumps/sets/tips automatically (never the touch you are about to make)
  if (b.side === 0) {
    const mate = 1; const tgt = { x: b.tx, y: clamp(b.ty, NET_Y + 0.05, 0.98) };
    if (b.by !== mate) moveTo(s, mate, tgt.x, tgt.y, SPEED.mate, dt);
    if (canTouch(s, mate) && Math.hypot(p.x - s.pl[0].x, p.y - s.pl[0].y) > REACH) {
      if (s.touches === 0) launch(s, mate, 'bump', s.pl[0].x, 0.62, p.z);
      else if (s.touches === 1) launch(s, mate, 'set', s.pl[0].x, 0.56, p.z);
      else launch(s, mate, 'tip', 0.5, 0.25, p.z);
    }
  }
  // computer: two players, the closer one plays: dig → set → spike to the open corner (hardest, hidden)
  if (b.side === 1 && s.t >= s.readyAt) {
    const near = Math.hypot(s.pl[2].x - b.tx, s.pl[2].y - b.ty) <= Math.hypot(s.pl[3].x - b.tx, s.pl[3].y - b.ty) ? 2 : 3;
    const i = b.by === near ? (near === 2 ? 3 : 2) : near;
    moveTo(s, i, b.tx, clamp(b.ty, 0.02, NET_Y - 0.05), SPEED.cpu, dt);
    if (canTouch(s, i)) {
      const open = s.pl[0].x < 0.5 ? 0.92 : 0.08;
      if (s.touches === 0) launch(s, i, 'bump', 0.5, 0.36, p.z);
      else if (s.touches === 1) launch(s, i, 'set', i === 2 ? s.pl[3].x : s.pl[2].x, 0.43, p.z);
      else launch(s, i, p.z > 1.0 ? 'spike' : 'tip', open + (rnd(s) * 2 - 1) * CPU_ERR, p.z > 1.0 ? 0.9 : 0.7, p.z);
    }
  } else if (b.side === 0) { moveTo(s, 2, 0.3, 0.22, SPEED.cpu * 0.5, dt); moveTo(s, 3, 0.7, 0.28, SPEED.cpu * 0.5, dt); }
  const g = s.ball!;
  // net: a ball crossing y = 0.5 below the net height is a fault for the team that played it
  if (g.ty !== g.y0) {
    const k = (NET_Y - g.y0) / (g.ty - g.y0);
    if (k > 0 && k < 1 && s.t - g.t0 >= k * g.T && !g.over) {
      const zNet = g.z0 * (1 - k) + 4 * g.h * k * (1 - k);
      if (zNet < NET_H) { point(s, sideOf(g.by) === 0 ? 1 : 0, 'Into the net.'); return s; }
      s.ball = { ...g, over: true };
    }
  }
  if (s.t - g.t0 >= g.T) {                                          // the ball lands
    const inCourt = g.tx >= 0 && g.tx <= 1 && g.ty >= 0 && g.ty <= 1;
    const landSide: Who = g.ty > NET_Y ? 0 : 1;
    if (!inCourt) point(s, sideOf(g.by) === 0 ? 1 : 0, 'Out.');
    else point(s, landSide === 0 ? 1 : 0, 'It hit the floor.');
  }
  return s;
}

export function simulate(you: (s: VB) => { move: number; fwd: number; shot: Shot | null; aim: number }, seed = 11, maxSec = 3600): VB {
  let s = vbNew(seed); const dt = 1 / 60;
  for (let i = 0; i < maxSec * 60 && s.winner == null; i++) { const a = you(s); if (a.shot) s = play(s, a.shot, a.aim); s = step(s, dt, a.move, a.fwd); }
  return s;
}
