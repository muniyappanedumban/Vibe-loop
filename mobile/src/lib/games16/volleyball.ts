// R77 Volleyball (vibeloop6): pure rules + ball flight (test/volleyball.test.ts). 2 vs 2 seen from above:
// you + a teammate (near side, y > 0.5) against two computer players (far side). Net at y = 0.5. Up to 3 touches per side:
// bump (a high pass to your side), set (a pass up near the net), spike (fast and steep over the net, only from a high ball near the net),
// or tip (a soft shot over). Rally scoring to 15, two clear (no cap). The ball must not land on your side. The computer side is fixed at
// the hardest setting and hidden from players: quick reads, accurate sets and spikes to the open court.
// Jump: you can't move in the air, but you reach higher and a spike is faster. In the air at the net you block: an attack that comes over where you
// are goes back to them. A serve can't be blocked, and a soft tip can go over the block. A block isn't one of your three touches.
// Said openly to players: the computer can mis-aim slightly, like a person (a small seeded scatter), nothing else is random.
import { fromSeat, seatOf } from './badminton';
export type Who = 0 | 1;
export type Shot = 'bump' | 'set' | 'spike' | 'tip' | 'serve' | 'block';
export type P = { x: number; y: number };
export type Ball = { x0: number; y0: number; tx: number; ty: number; t0: number; T: number; h: number; z0: number; side: Who; by: number; kind: Shot; over?: boolean; dead?: boolean; to?: number; own?: boolean };   // dead: into the net or out, so nobody can play it
/** Four phones: my seat, who serves, and who served last on each side (0 me, 1 my partner, 2 and 3 the others). */
export type Four = { seat: number; srv: number; prev: [number, number] };
export type VB = { ease?: number; four?: Four; jump: [number, number, number, number]; friend?: boolean; t: number; pl: [P, P, P, P]; ball: Ball | null; touches: number; score: [number, number]; server: Who; winner: Who | null;
  msg: string; seed: number; readyAt: number; idleFrom: number; last: string | null };
// players 0 = you, 1 = teammate (side 0); 2, 3 = computer (side 1)
export const NET_Y = 0.5, NET_H = 0.55, REACH = 0.12, HIT_Z: [number, number] = [0.2, 2.6];
export const SPEED = { you: 0.6, mate: 0.6, cpu: 0.78 }, CPU_REACT = 0.18, CPU_ERR = 0.05, POINTS = 15;
const SHOTS: Record<Shot, { T: number; h: number }> = { serve: { T: 1.3, h: 2.6 }, bump: { T: 1.0, h: 2.4 }, set: { T: 0.9, h: 2.2 }, spike: { T: 0.42, h: 0.4 }, tip: { T: 0.9, h: 1.2 }, block: { T: 0.55, h: 0.5 } };
export const JUMP_T = 0.7, JUMP_Z = 1, BLOCK_Z = 1.7, BLOCK_X = 0.12, BLOCK_Y = 0.12;   // seconds in the air, how high, what a standing player's hands reach, how wide and how near the net
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
/** Staff can make the computer team easier (ease 1 to 4, else 0). */
const feet = (s: VB) => 1 - 0.14 * (s.ease ?? 0);
const rnd = (s: VB) => { s.seed = (s.seed * 1103515245 + 12345) % 2147483648; return s.seed / 2147483648; };
const sideOf = (i: number): Who => (i < 2 ? 0 : 1);
const HOME: P[] = [{ x: 0.3, y: 0.78 }, { x: 0.7, y: 0.72 }, { x: 0.3, y: 0.22 }, { x: 0.7, y: 0.28 }];

const spot = (seat: number) => (seat < 2 ? HOME[seat] : { x: 1 - HOME[seat - 2].x, y: 1 - HOME[seat - 2].y });   // the same place on every phone
const home4 = (me: number) => [0, 1, 2, 3].map(i => { const p = spot(seatOf(me, i)); return me > 1 ? { x: 1 - p.x, y: 1 - p.y } : { ...p }; }) as VB['pl'];
export function vbNew(seed = 11): VB {
  return { t: 0, jump: [-9, -9, -9, -9], pl: HOME.map(p => ({ ...p })) as [P, P, P, P], ball: null, touches: 0, score: [0, 0], server: 0, winner: null,
    msg: 'Your serve.', seed, readyAt: 0, idleFrom: 0, last: null };
}

export function ballAt(s: VB) {
  const b = s.ball; if (!b) return null;
  const k = clamp((s.t - b.t0) / b.T, 0, 1);
  return { x: b.x0 + (b.tx - b.x0) * k, y: b.y0 + (b.ty - b.y0) * k, z: b.z0 * (1 - k) + 4 * b.h * k * (1 - k) };
}

/** How far player i is off the ground. */
export const high = (s: VB, i: number) => { const k = (s.t - s.jump[i]) / JUMP_T; return k > 0 && k < 1 ? 4 * JUMP_Z * k * (1 - k) : 0; };
const aloft = (s: VB, i: number) => s.t - s.jump[i] < JUMP_T;
const takeOff = (s: VB, i: number) => { s.jump = [...s.jump] as VB['jump']; s.jump[i] = s.t; };
/** You jump: to block at the net, or to spike harder. */
export function jump(s0: VB): VB {
  if (s0.winner != null || !s0.ball || aloft(s0, 0)) return s0;
  const s = { ...s0 }; takeOff(s, 0); return s;
}
/** Who blocks the attack that is crossing the net at x, height z? Only the players this phone runs. */
function blocker(s: VB, b: Ball, x: number, z: number): number | null {
  if ((b.kind !== 'spike' && b.kind !== 'tip') || b.dead) return null;
  const us = sideOf(b.by) === 1 ? (s.four && b.to !== 0 ? [] : [0, 1]) : s.friend ? [] : [2, 3];
  return us.find(i => high(s, i) > 0 && Math.abs(s.pl[i].y - NET_Y) <= BLOCK_Y && Math.abs(s.pl[i].x - x) <= BLOCK_X && z <= BLOCK_Z + high(s, i)) ?? null;
}

/** It will hit the net or land out: nobody can play it. */
const doomed = (b: Ball) => { const q = (NET_Y - b.y0) / (b.ty - b.y0); return (q > 0 && q < 1 && b.z0 * (1 - q) + 4 * b.h * q * (1 - q) < NET_H) || b.tx < 0 || b.tx > 1 || b.ty < 0 || b.ty > 1; };
export function canTouch(s: VB, i: number): boolean {
  const p = ballAt(s); const b = s.ball; if (!p || !b || b.dead || (s.four && b.to !== i)) return false;
  const mySide = sideOf(i) === 0 ? p.y > NET_Y : p.y < NET_Y;
  if (!mySide || b.by === i) return false;                          // the same player can't touch twice in a row
  return Math.hypot(p.x - s.pl[i].x, p.y - s.pl[i].y) <= REACH && p.z >= HIT_Z[0] && p.z <= HIT_Z[1] + high(s, i);
}

function launch(s: VB, by: number, kind: Shot, tx: number, ty: number, fromZ: number) {
  const c = SHOTS[kind]; const side = sideOf(by);
  const same = kind === 'bump' || kind === 'set';
  s.ball = { x0: s.pl[by].x, y0: s.pl[by].y, tx: clamp(tx, -0.05, 1.05), ty, t0: s.t, T: c.T, h: kind === 'spike' ? Math.min(c.h, fromZ) : c.h, z0: fromZ,
    side: same ? side : (side === 0 ? 1 : 0), by, kind };
  const b = s.ball; for (const k of ['x0', 'y0', 'tx', 'ty', 'z0', 'h'] as const) b[k] = Math.round(b[k] * 1000) / 1000;   // as it is sent: every phone sees one flight
  if (s.four) {                                                     // one phone answers for each ball: your partner after your touch, else whoever is nearest
    const them = side === 0 ? [2, 3] : [0, 1], d = (i: number) => Math.hypot(s.pl[i].x - b.tx, s.pl[i].y - b.ty);
    b.own = true; b.dead = doomed(b); b.to = same ? by ^ 1 : d(them[0]) <= d(them[1]) ? them[0] : them[1];
  }
  s.touches = same ? s.touches + 1 : 0; s.last = kind;
  if (sideOf(by) === 0 && !same) s.readyAt = s.t + CPU_REACT + 0.08 * (s.ease ?? 0);
}

/** You (player 0) play a shot. Bump/set keep it on your side (touch count), spike/tip send it over; spike needs a high ball near the net. */
export function play(s0: VB, kind: Shot, aimX = 0.5): VB {
  const s: VB = { ...s0, pl: s0.pl.map(p => ({ ...p })) as VB['pl'] };
  if (s.winner != null) return s0;
  if (!s.ball) { if (s.server !== 0 || (s.four && s.four.srv !== 0)) return s0; launch(s, 0, 'serve', aimX, 0.2, 1.0); s.msg = ''; return s; }
  if (!canTouch(s, 0)) { s.msg = 'Not in reach: move to the ball.'; return s; }
  const p = ballAt(s)!;
  if ((kind === 'bump' || kind === 'set') && aloft(s, 0)) { s.msg = 'In the air: spike or tip.'; return s; }
  if ((kind === 'bump' || kind === 'set') && s.touches >= 2) { s.msg = 'Third touch: send it over (spike or tip).'; return s; }
  if (kind === 'spike' && (p.z < 1.0 || s.pl[0].y > 0.66)) { s.msg = 'Spike needs a high ball close to the net.'; return s; }
  if (kind === 'bump') launch(s, 0, 'bump', s.pl[1].x, 0.6, p.z);
  else if (kind === 'set') launch(s, 0, 'set', s.four ? s.pl[1].x : s.pl[0].x, 0.56, p.z);
  else { const air = high(s, 0) > 0.3 && kind === 'spike'; launch(s, 0, kind, air ? clamp(aimX + (aimX < 0.5 ? -0.09 : 0.09), 0.03, 0.97) : aimX, kind === 'spike' ? 0.12 : 0.3, p.z); if (air) s.ball!.T = 0.34; }   // from a jump: faster and closer to the side line
  s.msg = ''; return s;
}

function point(s: VB, to: Who, why: string) {
  if (s.four) { const prev: [number, number] = [...s.four.prev]; if (to !== s.server) prev[to] ^= 1; s.four = { ...s.four, prev, srv: prev[to] }; }   // a side that wins the serve sends its other player
  s.score = [...s.score] as [number, number]; s.score[to] += 1; s.ball = null; s.server = to; s.touches = 0; s.idleFrom = s.t; s.jump = [-9, -9, -9, -9];
  const [a, b] = s.score; if ((a >= POINTS || b >= POINTS) && Math.abs(a - b) >= 2) s.winner = a > b ? 0 : 1;
  s.pl = s.four ? home4(s.four.seat) : HOME.map(p => ({ ...p })) as VB['pl'];
  s.msg = s.winner != null ? (s.winner === 0 ? 'You win the match!' : s.friend ? 'They win the match.' : 'The computer team wins.') : `${why} ${to === 0 ? 'Your point.' : 'Their point.'}`;
}

function moveTo(s: VB, i: number, gx: number, gy: number, sp: number, dt: number) {
  if (aloft(s, i)) return;                                          // nobody moves in the air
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
    if (s.server === 0 && (!s.four || s.four.srv === 0) && s.t - s.idleFrom > 4) launch(s, 0, 'serve', 0.5, 0.2, 1.0);
    if (s.server === 1 && !s.friend) launch(s, 2, 'serve', s.pl[0].x < 0.5 ? 0.9 : 0.1, 0.85, 1.0);
    return s;
  }
  const b = s.ball, p = ballAt(s)!;
  // teammate: goes to the landing spot on our side and bumps/sets/tips automatically (never the touch you are about to make)
  if (b.side === 0 && !s.four) {
    const mate = 1; const tgt = { x: b.tx, y: clamp(b.ty, NET_Y + 0.05, 0.98) };
    if (b.by !== mate) moveTo(s, mate, tgt.x, tgt.y, SPEED.mate, dt);
    if (canTouch(s, mate) && (!s.friend || s.t - b.t0 > 0.3) && (b.by === 0 || Math.hypot(p.x - s.pl[0].x, p.y - s.pl[0].y) > REACH)) {   // after your touch the next one is always theirs
      if (s.touches === 0) launch(s, mate, 'bump', s.pl[0].x, 0.62, p.z);
      else if (s.touches === 1) launch(s, mate, 'set', s.pl[0].x, 0.56, p.z);
      else launch(s, mate, 'tip', 0.5, 0.25, p.z);
    }
  }
  // computer: two players, the closer one plays: dig → set → spike to the open corner (hardest, hidden)
  if (s.friend) { /* the other phone moves its own team */ }
  else if (b.side === 1 && s.t >= s.readyAt) {
    const near = Math.hypot(s.pl[2].x - b.tx, s.pl[2].y - b.ty) <= Math.hypot(s.pl[3].x - b.tx, s.pl[3].y - b.ty) ? 2 : 3;
    const i = b.by === near ? (near === 2 ? 3 : 2) : near;
    moveTo(s, i, b.tx, clamp(b.ty, 0.02, NET_Y - 0.05), SPEED.cpu * feet(s), dt);
    if (canTouch(s, i)) {
      const open = s.pl[0].x < 0.5 ? 0.92 : 0.08;
      if (s.touches === 0) launch(s, i, 'bump', 0.5, 0.36, p.z);
      else if (s.touches === 1) launch(s, i, 'set', i === 2 ? s.pl[3].x : s.pl[2].x, 0.43, p.z);
      else {
        const wall = [0, 1].some(q => aloft(s, q) && Math.abs(s.pl[q].x - s.pl[i].x) <= BLOCK_X * 1.5 && s.pl[q].y - NET_Y <= BLOCK_Y);   // they see a block and sometimes play over it
        const kind = p.z > 1.0 && !(wall && rnd(s) < 0.5) ? 'spike' : 'tip'; launch(s, i, kind, open + (rnd(s) * 2 - 1) * (CPU_ERR + 0.05 * (s.ease ?? 0)), kind === 'spike' ? 0.9 : 0.7, p.z);
      }
    }
  } else if (b.side === 0 && b.kind === 'set') {                     // they see your attack coming: one goes to the net and jumps as the ball comes down
    const i = Math.abs(s.pl[2].x - b.tx) <= Math.abs(s.pl[3].x - b.tx) ? 2 : 3, o = 5 - i;
    moveTo(s, i, b.tx, NET_Y - 0.06, SPEED.cpu * feet(s), dt); moveTo(s, o, 0.5, 0.2, SPEED.cpu * 0.5, dt);
    if (!aloft(s, i) && s.t - b.t0 > b.T * 0.62 && Math.abs(s.pl[i].x - b.tx) < BLOCK_X) takeOff(s, i);
  } else if (b.side === 0) { moveTo(s, 2, 0.3, 0.22, SPEED.cpu * 0.5, dt); moveTo(s, 3, 0.7, 0.28, SPEED.cpu * 0.5, dt); }
  const g = s.ball!;
  if (s.four && (g.dead ? g.by : s.t - g.t0 >= g.T ? g.to : 0) !== 0) return s;   // four phones: the hitter gives up a bad ball, whoever had to play it a missed one
  // net: a ball crossing y = 0.5 below the net height is a fault for the team that played it
  if (g.ty !== g.y0) {
    const k = (NET_Y - g.y0) / (g.ty - g.y0);
    if (k > 0 && k < 1 && s.t - g.t0 >= k * g.T && !g.over) {
      const zNet = g.z0 * (1 - k) + 4 * g.h * k * (1 - k);
      if (zNet < NET_H && s.friend && sideOf(g.by) === 1) return s;   // their fault: their phone gives up the point
      if (zNet < NET_H) { point(s, sideOf(g.by) === 0 ? 1 : 0, 'Into the net.'); return s; }
      const x = g.x0 + (g.tx - g.x0) * k, i = blocker(s, g, x, zNet);
      if (i != null) { launch(s, i, 'block', x + (rnd(s) - 0.5) * 0.3, sideOf(i) === 0 ? 0.3 : 0.7, Math.max(zNet, 1)); s.ball!.x0 = x; s.msg = sideOf(i) === 0 ? (i ? 'Your partner blocked it!' : 'Blocked!') : 'They blocked it.'; return s; }
      s.ball = { ...g, over: true };
    }
  }
  if (s.t - g.t0 >= g.T) {                                          // the ball lands
    const inCourt = g.tx >= 0 && g.tx <= 1 && g.ty >= 0 && g.ty <= 1;
    const landSide: Who = g.ty > NET_Y ? 0 : 1;
    if (s.friend && (inCourt ? landSide : sideOf(g.by)) === 1) return s;   // whoever loses the point says so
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

// ---- two phones (useGameLink.ts): each phone runs its own team (you and a teammate) and gives up the points it loses. In thousandths.
const KINDS: Shot[] = ['serve', 'bump', 'set', 'spike', 'tip', 'block']; const th = (v: number) => Math.round(v * 1000);
/** What the other phone must hear about: a touch by my team, or a point I lost. Null: nothing. */
export function vbEvent(a: VB, b: VB): number[] | null {
  const c = b.ball && b.ball.by < 2 && (!a.ball || a.ball.t0 !== b.ball.t0 || a.ball.by !== b.ball.by) ? b.ball : null;
  if (!c && b.score[1] === a.score[1]) return null;
  return [...b.score, b.server, b.winner ?? -1, ...(c ? [b.touches, KINDS.indexOf(c.kind), c.by, c.side, ...[c.x0, c.y0, c.tx, c.ty, c.T, c.h, c.z0].map(th)] : [])];
}
/** The other phone's event on my court: everything turned round, the flight starting now. Anything malformed changes nothing. */
export function vbApply(s: VB, v: number[]): VB {
  if ((v.length !== 4 && v.length !== 5 && v.length !== 15) || !v.every(Number.isFinite)) return s;
  const flip = (w: number) => (w === 0 || w === 1 ? ((1 - w) as Who) : null); const server = flip(v[2]); if (server == null) return s;
  const n: VB = { ...s, score: [v[1], v[0]], server, winner: flip(v[3]), ball: null, touches: 0 };
  if (v.length < 15) n.jump = [-9, -9, -9, -9];
  if (v.length < 15) return { ...n, pl: HOME.map(p => ({ ...p })) as VB['pl'], idleFrom: s.t, msg: n.winner === 0 ? 'You win the match!' : n.winner === 1 ? 'They win the match.' : v.length === 5 ? 'You took too long. Their point.' : 'Your point.' };
  const kind = KINDS[v[5]], side = flip(v[7]); const [x0, y0, tx, ty, T, h, z0] = v.slice(8).map(x => x / 1000);
  if (!kind || side == null || (v[6] !== 0 && v[6] !== 1) || T < 0.3 || T > 3) return s;
  const b: Ball = { x0: 1 - x0, y0: 1 - y0, tx: 1 - tx, ty: 1 - ty, t0: s.t, T, h, z0, side, by: v[6] + 2, kind };
  const pl = s.pl.map(p => ({ ...p })) as VB['pl']; pl[b.by] = { x: b.x0, y: b.y0 };
  return { ...n, pl, touches: v[4], ball: { ...b, dead: doomed(b) }, last: kind, msg: kind === 'block' ? 'They blocked it.' : '' };
}
/** The referee of a competition (backend/app/game_rules/volleyball_ref.py) refused my touch: I lose the rally. */
export const vbLose = (s0: VB): VB => { const s = { ...s0 }; if (s.winner == null) point(s, 1, 'That touch didn’t count.'); return s; };
/** A competition: they went silent in the middle of the match, so I ask the referee for the rally. Null: they still have time, or it is up to me. */
export function vbClaim(s0: VB): { g: VB; v: number[] } | null {
  const b = s0.ball, owes = b ? (doomed(b) ? sideOf(b.by) : b.side) : s0.server; if (s0.winner != null || owes !== 1 || s0.t - (b ? b.t0 + b.T + 8 : s0.idleFrom + 16) <= 0) return null;
  const g = { ...s0 }; point(g, 0, 'They didn’t answer.'); return { g, v: [...g.score, g.server, g.winner ?? -1, 1] };
}
/** For useLiveGame. */
export const VB_LIVE = {
  lose: vbLose, claim: vbClaim,
  start: (iServe: boolean): VB => ({ ...vbNew(), friend: true, server: iServe ? 0 : 1, msg: iServe ? 'Your serve.' : 'They serve.' }), event: vbEvent, apply: vbApply,
  stand: (s: VB) => [...[s.pl[0].x, s.pl[0].y, s.pl[1].x, s.pl[1].y].map(th), aloft(s, 0) ? th(s.t - s.jump[0]) : -1],   // the last: how long I have been in the air
  at: (s: VB, p: number[]): VB => (p.length === 5 ? { ...s, jump: [s.jump[0], s.jump[1], p[4] < 0 ? -9 : s.t - p[4] / 1000, -9], pl: [s.pl[0], s.pl[1], { x: 1 - p[0] / 1000, y: 1 - p[1] / 1000 }, { x: 1 - p[2] / 1000, y: 1 - p[3] / 1000 }] } : s),
};

// ---- four phones, two against two (as in badminton.ts): every event is the whole score and serve order, seen from seat 0's side, and one phone at a time may speak.
// Whoever has to play an attack also says whether their team's block stopped it.
export function vbEvent4(a: VB, b: VB): number[] | null {
  const f = b.four!, me = f.seat, far = me > 1, way = (v: number) => th(far ? 1 - v : v), two = (x: number[]) => (far ? [x[1], x[0]] : x); const c = b.ball?.own && (a.ball?.t0 !== b.ball.t0 || a.ball.by !== b.ball.by) ? b.ball : null;
  if (!c && a.score.join() === b.score.join()) return null;
  return [...two(b.score), seatOf(me, f.srv), b.winner == null ? -1 : far ? 1 - b.winner : b.winner, ...two(f.prev).map(i => seatOf(me, i)),
    ...(c ? [b.touches, KINDS.indexOf(c.kind), seatOf(me, c.by), seatOf(me, c.to!), c.dead ? 1 : 0, way(c.x0), way(c.y0), way(c.tx), way(c.ty), th(c.T), th(c.h), th(c.z0)] : [])];
}
export function vbApply4(s: VB, v: number[]): VB {
  if ((v.length !== 6 && v.length !== 18) || !v.every(Number.isInteger)) return s;
  const me = s.four!.seat, far = me > 1, [sa, sb, srv, win, pa, pb] = v, seat = (q: number) => q >= 0 && q <= 3, i = (q: number) => fromSeat(me, q), way = (x: number) => (far ? 1 - x : x);
  if (!seat(srv) || win < -1 || win > 1 || pa >> 1 !== 0 || pb >> 1 !== 1) return s;
  const winner = win < 0 ? null : ((far ? 1 - win : win) as Who), server = sideOf(i(srv));
  const n: VB = { ...s, score: far ? [sb, sa] : [sa, sb], server, winner, ball: null, touches: 0, four: { seat: me, srv: i(srv), prev: far ? [i(pb), i(pa)] : [i(pa), i(pb)] } };
  if (v.length === 6) return { ...n, pl: home4(me), jump: [-9, -9, -9, -9], idleFrom: s.t, msg: winner === 0 ? 'You win the match!' : winner === 1 ? 'They win the match.' : n.score[0] > s.score[0] ? 'Your point.' : 'Their point.' };
  const [touches, k, by, to, dead, ...r] = v.slice(6), [x0, y0, tx, ty, T, h, z0] = r.map(x => x / 1000), kind = KINDS[k];
  if (!seat(by) || !seat(to) || by === to || !kind || T < 0.3 || T > 3 || touches < 0 || touches > 3) return s;
  const pl = s.pl.map(p => ({ ...p })) as VB['pl']; if (i(by) !== 0) pl[i(by)] = { x: way(x0), y: way(y0) };
  return { ...n, pl, touches, last: kind, msg: kind !== 'block' ? '' : sideOf(i(by)) ? 'They blocked it.' : 'Your side blocked it!',
    ball: { x0: way(x0), y0: way(y0), tx: way(tx), ty: way(ty), t0: s.t, T, h, z0, kind, side: sideOf(i(to)), by: i(by), to: i(to), dead: !!dead } };
}
export const VB_LIVE4 = {
  seats: 4,
  start: (_first: boolean, seat = 0): VB => { const i = (q: number) => fromSeat(seat, q), srv = i(0);   // each side's last server: so that the other one starts when it wins the serve
    return { ...vbNew(), friend: true, pl: home4(seat), server: sideOf(srv), four: { seat, srv, prev: seat > 1 ? [i(3), i(0)] : [i(0), i(3)] }, msg: srv === 0 ? 'Your serve.' : srv === 1 ? 'Your partner serves.' : 'They serve.' }; },
  event: vbEvent4, apply: vbApply4,
  stand: (s: VB) => { const far = s.four!.seat > 1; return [s.four!.seat, th(far ? 1 - s.pl[0].x : s.pl[0].x), th(far ? 1 - s.pl[0].y : s.pl[0].y), aloft(s, 0) ? th(s.t - s.jump[0]) : -1]; },
  at: (s: VB, p: number[]): VB => {
    const me = s.four!.seat, i = fromSeat(me, p[0]); if (p.length !== 4 || !(p[0] >= 0 && p[0] <= 3) || p[0] === me) return s;
    const pl = [...s.pl] as VB['pl'], jump = [...s.jump] as VB['jump'], way = (x: number) => (me > 1 ? 1 - x / 1000 : x / 1000); pl[i] = { x: way(p[1]), y: way(p[2]) }; jump[i] = p[3] < 0 ? -9 : s.t - p[3] / 1000; return { ...s, pl, jump };
  },
};
