// R77 Badminton (vibeloop6): pure rules + shuttle flight, no imports (test/badminton.test.ts). Singles, you vs the computer; doubles, you and a computer partner vs two.
// Court seen from above: x 0..1 across, y 0..1 along; the net is at y = 0.5. You play the near half (y > 0.5), the computer the far half.
// A shot sets the shuttle's flight: from the hitter to a landing point in time T, with an arc of height h (z). Real badminton scoring:
// rally point to 21, win by 2, cap 30; the rally winner serves. Difficulty is fixed at the hardest setting and hidden from players:
// the computer reads every shot, moves fast and aims for the corner farthest from you; your timing window is short.
// Said openly to players: the computer can mis-aim slightly, like a person (a small seeded scatter), nothing else is random.
export type Who = 0 | 1;                         // 0 = you, 1 = computer
export type Shot = 'clear' | 'drop' | 'smash' | 'drive';
export type Flight = { x0: number; y0: number; tx: number; ty: number; t0: number; T: number; h: number; by: Who; kind: Shot; z0: number; cleared?: boolean; dead?: boolean; to?: number; who?: number; serve?: boolean };   // doubles: to = whose shuttle it is, serve = only that player may return it; dead: it will hit the net, so nobody can return it
/** Doubles. Players: 0 you, 1 your partner, 2 and 3 the other side (me = 0, cpu = 2, a = 1, b = 3). right = who stands in each side's right-hand court. */
export type Pair = { a: { x: number; y: number }; b: { x: number; y: number }; srv: number; right: [number, number] };
export type Bad = { ease?: number; seat?: number; pair?: Pair; friend?: boolean; idleFrom?: number; t: number; me: { x: number; y: number }; cpu: { x: number; y: number }; sh: Flight | null; score: [number, number];
  server: Who; winner: Who | null; msg: string; seed: number; cpuReadyAt: number; rally: number; last: string | null };

export const NET_Y = 0.5, NET_H = 0.42;              // net height in the same unit as z (shuttle height)
export const REACH = 0.13;                            // racket reach (court units)
export const HIT_Z: [number, number] = [0.25, 2.2];   // the shuttle must be between these heights to be hit
export const SPEED = { me: 0.68, cpu: 0.9 };          // court units per second (hardest: the computer is faster)
export const CPU_REACT = 0.16;                        // seconds the computer needs to react to a new shot (hardest, hidden)
export const CPU_ERR = 0.045;                         // aim scatter of the computer (small: hardest)
export const PAIR_SPEED = 0.6, PAIR_TIRE = 3;          // doubles: each player has half a court, so they are slower and tire in long rallies
export const POINTS = 21, CAP = 30;
const SHOT: Record<Shot, { T: number; h: number; deep: number }> = {
  clear: { T: 1.25, h: 3.2, deep: 0.92 }, drop: { T: 0.95, h: 1.05, deep: 0.62 }, smash: { T: 0.42, h: 0.6, deep: 0.82 }, drive: { T: 0.7, h: 0.75, deep: 0.8 } };

/** Staff can make the computer easier (ease 1 to 4, else 0): slower feet, later reactions, a shakier hand. */
const feet = (s: Bad) => 1 - 0.14 * (s.ease ?? 0), react = (s: Bad) => CPU_REACT + 0.08 * (s.ease ?? 0), shake = (s: Bad) => CPU_ERR + 0.04 * (s.ease ?? 0);
const mil = (v: number) => Math.round(v * 1000) / 1000;
const rnd = (s: Bad) => { s.seed = (s.seed * 1103515245 + 12345) % 2147483648; return s.seed / 2147483648; };
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

const copy = (s: Bad): Bad => ({ ...s, me: { ...s.me }, cpu: { ...s.cpu }, ...(s.pair ? { pair: { ...s.pair, a: { ...s.pair.a }, b: { ...s.pair.b } } } : {}) });

export function badNew(seed = 7): Bad {
  const s: Bad = { t: 0, me: { x: 0.5, y: 0.82 }, cpu: { x: 0.5, y: 0.18 }, sh: null, score: [0, 0], server: 0, winner: null, msg: 'Your serve: pick a shot.', seed, cpuReadyAt: 0, rally: 0, last: null };
  return s;
}

/** Where the shuttle is now (x, y, z = height). */
export function shuttle(s: Pick<Bad, 't' | 'sh'>): { x: number; y: number; z: number } | null {
  const f = s.sh; if (!f) return null;
  const k = clamp((s.t - f.t0) / f.T, 0, 1);
  return { x: f.x0 + (f.tx - f.x0) * k, y: f.y0 + (f.ty - f.y0) * k, z: f.z0 * (1 - k) + 4 * f.h * k * (1 - k) };
}

export function reach(s: Bad, who: Who): boolean {
  const p = shuttle(s); const f = s.sh; if (!p || !f || f.by === who || f.dead) return false;
  if ((f.serve || s.seat != null) && f.to !== (who === 0 ? 0 : 2)) return false;   // four phones: one phone answers for each shuttle
  return near(s, who, who === 0 ? s.me : s.cpu);
}
function near(s: Bad, who: Who, pl: { x: number; y: number }): boolean {
  const p = shuttle(s); if (!p) return false; const own = who === 0 ? p.y > NET_Y : p.y < NET_Y;
  return own && Math.hypot(p.x - pl.x, p.y - pl.y) <= REACH && p.z >= HIT_Z[0] && p.z <= HIT_Z[1];
}

function launch(s: Bad, by: Who, kind: Shot, aimX: number, fromZ: number) {
  const at = by === 0 ? s.me : s.cpu, pl = { x: mil(at.x), y: mil(at.y) }; const c = SHOT[kind]; fromZ = mil(fromZ);   // thousandths, as they are sent: every phone and the referee see one flight
  const depth = c.deep * 0.5;                                   // distance past the net
  const ty = by === 0 ? NET_Y - depth : NET_Y + depth;
  s.sh = { x0: pl.x, y0: pl.y, tx: mil(clamp(aimX, 0.02, 0.98)), ty, t0: s.t, T: c.T, h: kind === 'smash' ? Math.min(c.h, fromZ) : c.h, by, kind, z0: fromZ };
  s.last = kind; s.rally += 1;
  if (by === 0) s.cpuReadyAt = s.t + react(s);
}

/** You hit (or serve). Allowed only when the shuttle is in reach on your side, or to serve. A smash needs the shuttle high. */
export function hit(s0: Bad, kind: Shot, aimX = 0.5): Bad {
  const s: Bad = copy(s0);
  if (s.winner != null) return s0;
  if (!s.sh) {                                                  // serve: only a low serve (drop) or high serve (clear)
    if (s.server !== 0) return s0;
    if (s.pair) { if (s.pair.srv !== 0) return s0; pairServe(s, kind === 'clear' ? 'clear' : 'drop', aimX); s.msg = ''; return s; }
    launch(s, 0, kind === 'clear' ? 'clear' : 'drop', aimX, 1.0); s.msg = ''; return s;
  }
  if (!reach(s, 0)) { s.msg = s.sh.by === 1 && s.sh.to === 1 && s.seat != null ? 'Your partner has this one.' : s.sh.serve && s.sh.to === 1 ? 'Your partner receives this serve.' : 'Too far: move under the shuttle first.'; return s; }
  const p = shuttle(s)!;
  if (kind === 'smash' && p.z < 1.1) { s.msg = 'Too low to smash.'; return s; }
  if (s.pair) pairHit(s, 0, kind, aimX, p.z); else launch(s, 0, kind, aimX, p.z);
  s.msg = ''; return s;
}

function point(s: Bad, to: Who, why: string) {
  s.score = [...s.score] as [number, number]; s.score[to] += 1; s.sh = null; const kept = s.server === to; s.server = to; s.rally = 0;
  const [a, b] = s.score;
  if ((a >= POINTS || b >= POINTS) && Math.abs(a - b) >= 2) s.winner = a > b ? 0 : 1;
  if (a === CAP || b === CAP) s.winner = a === CAP ? 0 : 1;
  s.me = { x: 0.5, y: 0.82 }; s.cpu = { x: 0.5, y: 0.18 }; s.idleFrom = s.t;
  if (s.pair) pairPoint(s, kept);
  s.msg = s.winner != null ? (s.winner === 0 ? 'You win the match!' : s.friend || s.pair ? 'They win the match.' : 'The computer wins the match.') : `${why} ${to === 0 ? 'Your point.' : s.friend || s.pair ? 'Their point.' : 'Computer’s point.'}`;
}

export function inCourt(x: number, y: number) { return x >= 0 && x <= 1 && y >= 0 && y <= 1; }

/** Advance time by dt seconds. move = -1/0/1 sideways, fwd = -1/0/1 (towards / away from the net) for you. */
export function step(s0: Bad, dt: number, move = 0, fwd = 0): Bad {
  const s: Bad = copy(s0);
  if (s.winner != null) return s0;
  s.t += dt;
  s.me.x = clamp(s.me.x + move * SPEED.me * dt, 0.03, 0.97); s.me.y = clamp(s.me.y + fwd * SPEED.me * dt, NET_Y + 0.06, 0.98);
  if (s.pair) pairMove(s, dt);
  // you have 4 s to serve; then a low serve goes automatically (no stalling). The computer serves at once.
  if (!s.pair && !s.sh && s.server === 0 && s.t - (s.idleFrom ?? 0) > 4) { launch(s, 0, 'drop', 0.5, 1.0); return s; }
  // the computer reads and chases every shot
  if (!s.pair && !s.sh && s.server === 1 && !s.friend) { launch(s, 1, rnd(s) < 0.5 ? 'drop' : 'clear', s.me.x < 0.5 ? 0.9 : 0.1, 1.0); return s; }
  const f = s.sh;
  if (s.friend || s.pair) { /* the other phone moves its own player; pairMove has moved everybody in doubles */ }
  else if (f && f.by === 0 && s.t >= s.cpuReadyAt) {
    // go to where the shuttle will be hittable on its way down (a point near the landing spot)
    const gx = f.tx, gy = clamp(f.ty - 0.04, 0.04, NET_Y - 0.06);
    const dx = gx - s.cpu.x, dy = gy - s.cpu.y, d = Math.hypot(dx, dy), m = Math.min(d, SPEED.cpu * feet(s) * dt);
    if (d > 1e-6) { s.cpu.x += dx / d * m; s.cpu.y += dy / d * m; }
    if (reach(s, 1)) {
      const p = shuttle(s)!;
      const kind: Shot = p.z > 1.3 && s.cpu.y > 0.22 ? 'smash' : s.me.y > 0.78 ? 'drop' : 'clear';
      const aim = (s.me.x < 0.5 ? 0.93 : 0.07) + (rnd(s) * 2 - 1) * shake(s);
      launch(s, 1, kind, aim, p.z);
    }
  } else if (f && f.by === 1 && s.t >= s.cpuReadyAt) {
    const dx = 0.5 - s.cpu.x, dy = 0.22 - s.cpu.y, d = Math.hypot(dx, dy), m = Math.min(d, SPEED.cpu * 0.6 * dt);   // back to base
    if (d > 1e-6) { s.cpu.x += dx / d * m; s.cpu.y += dy / d * m; }
  }
  const g = s.sh;
  if (g) {
    if (s.seat != null && (g.dead ? g.who : s.t - g.t0 >= g.T ? g.to : 0) !== 0) return s;   // four phones: the hitter gives up a netted shot, the receiver a missed one
    const p = shuttle(s)!;
    // the net: a shuttle that crosses y = 0.5 below the net height is a fault for the hitter
    const k = (NET_Y - g.y0) / (g.ty - g.y0);
    if (k > 0 && k < 1 && s.t - g.t0 >= k * g.T && !g.cleared) {
      const zNet = g.z0 * (1 - k) + 4 * g.h * k * (1 - k);
      if (zNet < NET_H && s.friend && g.by === 1) return s;      // their fault: their phone gives up the point
      if (zNet < NET_H) { point(s, g.by === 0 ? 1 : 0, 'Into the net.'); return s; }
      s.sh = { ...g, cleared: true };
    }
    if (s.t - g.t0 >= g.T) {                                    // landed
      if (s.friend && g.by === 0) return s;                     // on their side: their phone says whether they missed it
      const out = !inCourt(g.tx, g.ty);
      const winner: Who = out ? (g.by === 0 ? 1 : 0) : g.by;
      point(s, winner, out ? 'Out.' : 'It landed in.');
      return s;
    }
    void p;
  }
  return s;
}

// ---- doubles: real service courts and order. The side that wins the rally serves; a server who keeps winning changes courts each point;
// a new serving side serves from the right on an even score and from the left on an odd one. Only the player diagonally opposite may return a serve.
const man = (s: Bad, i: number) => [s.me, s.pair!.a, s.cpu, s.pair!.b][i];
const side = (i: number): Who => (i < 2 ? 0 : 1);
/** The x of player i's own court. Each side faces the net, so "right" is x > 0.5 for you and x < 0.5 for them. */
const courtX = (s: Bad, i: number) => ((s.pair!.right[side(i)] === i) === (side(i) === 0) ? 0.75 : 0.25);
function pairStand(s: Bad) {
  for (let i = 0; i < 4; i++) { const m = man(s, i); m.x = courtX(s, i); m.y = side(i) === 0 ? 0.78 : 0.22; }
}
export function badDoubles(seed = 7): Bad {
  const s: Bad = { ...badNew(seed), pair: { a: { x: 0, y: 0 }, b: { x: 0, y: 0 }, srv: 0, right: [0, 2] } };
  pairStand(s); return s;
}
/** Is it you who has to serve now? */
export const myServe = (s: Bad) => !s.sh && s.server === 0 && s.winner == null && (!s.pair || s.pair.srv === 0);
function pairPoint(s: Bad, kept: boolean) {
  const p = s.pair!, w = s.server, two = w * 2, other = (i: number) => two + 1 - (i - two); const right: [number, number] = [...p.right];
  if (kept) right[w] = other(right[w]);
  s.pair = { ...p, right, srv: kept ? p.srv : s.score[w] % 2 === 0 ? right[w] : other(right[w]) };
  pairStand(s);
}
/** Where the other side is most open (x), seen by `by`. */
export function openX(s: Bad, by: Who): number {
  const them = by === 0 ? [2, 3] : [0, 1]; const gap = (x: number) => Math.min(...them.map(i => Math.abs(man(s, i).x - x)));
  return [0.07, 0.5, 0.93].reduce((a, b) => (gap(b) > gap(a) ? b : a));
}
function pairHit(s: Bad, i: number, kind: Shot, aimX: number, z: number) {
  const by = side(i), m = man(s, i); launch(s, by, kind, 0.5, z);
  const f = s.sh!; f.x0 = mil(m.x); f.y0 = mil(m.y); f.tx = mil(clamp(aimX, -0.1, 1.1));
  const d = (k: number) => Math.hypot(man(s, k).x - f.tx, man(s, k).y - f.ty); const [a, b] = by === 0 ? [2, 3] : [0, 1];
  f.to = d(a) <= d(b) ? a : b; f.who = i; s.cpuReadyAt = s.t + (by === 0 ? react(s) : CPU_REACT);
}
function pairServe(s: Bad, kind: Shot, aim: number) {
  const i = s.pair!.srv, them = 1 - side(i); const fromRight = s.pair!.right[side(i)] === i; const r = s.pair!.right[them];
  const to = fromRight ? r : them * 2 + 1 - (r - them * 2);                   // diagonally opposite
  pairHit(s, i, kind, courtX(s, to) + (clamp(aim, 0, 1) - 0.5) * 0.3, 1.0);
  s.sh!.ty = clamp(s.sh!.ty, 0.08, 0.92); s.sh!.to = to; s.sh!.serve = true;    // inside the doubles long service line
}
function pairMove(s: Bad, dt: number) {
  if (!s.sh) {
    const wait = s.t - (s.idleFrom ?? 0);
    if (s.pair!.srv === 0 ? wait > 4 : s.seat == null && wait > 0.8) pairServe(s, s.pair!.srv !== 0 && rnd(s) < 0.5 ? 'clear' : 'drop', rnd(s));
    return;
  }
  if (s.seat != null) return;                                                  // the other three are people on their own phones
  for (const i of [1, 2, 3]) {
    const f = s.sh, m = man(s, i), near0 = side(i) === 0, mine = f.by !== side(i) && f.to === i;
    if (mine && s.t < s.cpuReadyAt) continue;
    const gx = mine ? f.tx : courtX(s, i), gy = !mine ? (near0 ? 0.78 : 0.22) : near0 ? clamp(f.ty + 0.04, NET_Y + 0.06, 0.96) : clamp(f.ty - 0.04, 0.04, NET_Y - 0.06);
    const dx = gx - m.x, dy = gy - m.y, d = Math.hypot(dx, dy), go = Math.min(d, (mine ? PAIR_SPEED : 0.54) * (near0 ? 1 : feet(s)) * dt);
    if (d > 1e-6) { m.x += dx / d * go; m.y += dy / d * go; }
    if (!mine || f.dead || !inCourt(f.tx, f.ty) || !near(s, side(i), m)) continue;      // a shuttle going out is left alone
    const z = shuttle(s)!.z, back = near0 ? 1 - m.y : m.y;
    const err = (near0 ? CPU_ERR : shake(s)) * (1 + (s.rally / PAIR_TIRE) ** 2);                                     // long rallies tire the computer players, on both sides alike
    pairHit(s, i, z > 1.3 && back > 0.22 ? 'smash' : rnd(s) < 0.5 ? 'drop' : 'clear', openX(s, side(i)) + (rnd(s) * 2 - 1) * err, z);
  }
}

/** Plays a whole match with your side driven by `you(s)` (returns a shot or null each tick). For tests and for the server's sanity check. */
export function simulate(you: (s: Bad) => { move: number; fwd: number; shot: Shot | null; aim: number }, seed = 7, maxSec = 3600, start = badNew(seed)): Bad {
  let s = start; const dt = 1 / 60;
  for (let i = 0; i < maxSec * 60 && s.winner == null; i++) {
    const a = you(s); if (a.shot) s = hit(s, a.shot, a.aim); s = step(s, dt, a.move, a.fwd);
  }
  return s;
}

// ---- two phones (useGameLink): each phone runs its own half and whoever loses a point gives it up. Whole numbers only, in thousandths.
const KINDS: Shot[] = ['clear', 'drop', 'smash', 'drive']; const th = (v: number) => Math.round(v * 1000);
/** What the other phone must hear about: my shot, or a point I lost. Null: nothing. */
export function badEvent(a: Bad, b: Bad): number[] | null {
  const shot = b.sh && b.sh.by === 0 && (!a.sh || a.sh.by !== 0 || a.sh.t0 !== b.sh.t0) ? b.sh : null;
  if (!shot && b.score[1] === a.score[1]) return null;
  return [...b.score, b.server, b.winner ?? -1, ...(shot ? [KINDS.indexOf(shot.kind), th(shot.x0), th(shot.y0), th(shot.tx), th(shot.ty), th(shot.T), th(shot.h), th(shot.z0)] : [])];
}
/** The other phone's event on my court: everything turned round, the flight starting now. Anything malformed changes nothing. */
export function badApply(s: Bad, v: number[]): Bad {
  if ((v.length !== 4 && v.length !== 5 && v.length !== 12) || !v.every(Number.isFinite)) return s;
  const flip = (w: number) => (w === 0 || w === 1 ? ((1 - w) as Who) : null); const server = flip(v[2]); if (server == null) return s;
  const n: Bad = { ...s, score: [v[1], v[0]], server, winner: flip(v[3]), sh: null };
  if (v.length < 12) return { ...n, me: { x: 0.5, y: 0.82 }, cpu: { x: 0.5, y: 0.18 }, rally: 0, idleFrom: s.t, msg: n.winner === 0 ? 'You win the match!' : n.winner === 1 ? 'They win the match.' : v.length === 5 ? 'You took too long. Their point.' : 'Your point.' };
  const [k, x0, y0, tx, ty, T, h, z0] = v.slice(4).map(x => x / 1000); const kind = KINDS[Math.round(k * 1000)]; if (!kind || T < 0.3 || T > 3) return s;
  const f: Flight = { x0: 1 - x0, y0: 1 - y0, tx: 1 - tx, ty: 1 - ty, t0: s.t, T, h, z0, by: 1, kind }; const q = (NET_Y - f.y0) / (f.ty - f.y0);
  return { ...n, sh: { ...f, dead: f.z0 * (1 - q) + 4 * f.h * q * (1 - q) < NET_H }, cpu: { x: f.x0, y: f.y0 }, last: kind, rally: s.rally + 1, msg: '' };
}
/** The referee of a competition refused my shot: I lose the rally. */
export const badLose = (s0: Bad): Bad => { const s = copy(s0); if (s.winner == null) point(s, 1, 'That shot didn’t count.'); return s; };
/** A competition: they went silent in the middle of the match, so I ask the referee for the rally. Null: they still have time. */
export function badClaim(s0: Bad): { g: Bad; v: number[] } | null {
  const f = s0.sh; if (s0.winner != null || !(f ? (f.by === 0) !== netZ(f) < NET_H && s0.t - f.t0 > f.T + 8 : s0.server === 1 && s0.t - (s0.idleFrom ?? 0) > 16)) return null;
  const g = copy(s0); point(g, 0, 'They didn’t answer.'); return { g, v: [...g.score, g.server, g.winner ?? -1, 1] };
}
/** For useLiveGame. */
export const BAD_LIVE = {
  lose: badLose, claim: badClaim,
  start: (iServe: boolean): Bad => ({ ...badNew(), friend: true, server: iServe ? 0 : 1, msg: iServe ? 'Your serve: pick a shot.' : 'They serve.' }), event: badEvent, apply: badApply,
  stand: (s: Bad) => [th(s.me.x), th(s.me.y)], at: (s: Bad, p: number[]): Bad => (p.length === 2 ? { ...s, cpu: { x: 1 - p[0] / 1000, y: 1 - p[1] / 1000 } } : s),
};

// ---- four phones, two against two. Seats 0 and 1 play 2 and 3. Every event is the whole score and serve order, seen from seat 0's side, so a phone
// that missed one is right again with the next. Only one phone may speak at a time: the server, then whoever the shuttle goes to (or who netted it).
export const seatOf = (me: number, i: number) => (i === 0 ? me : i === 1 ? me ^ 1 : (me < 2 ? 2 : 0) + i - 2);
export const fromSeat = (me: number, q: number) => (q === me ? 0 : q === (me ^ 1) ? 1 : 2 + (q & 1));
const netZ = (f: Flight) => { const q = (NET_Y - f.y0) / (f.ty - f.y0); return f.z0 * (1 - q) + 4 * f.h * q * (1 - q); };
export function badEvent4(a: Bad, b: Bad): number[] | null {
  const me = b.seat!, p = b.pair!, far = me > 1, way = (v: number) => th(far ? 1 - v : v); const shot = b.sh && b.sh.who === 0 && a.sh?.t0 !== b.sh.t0 ? b.sh : null;
  if (!shot && a.score.join() === b.score.join()) return null;
  const two = (x: [number, number]) => (far ? [x[1], x[0]] : x);
  return [...two(b.score), seatOf(me, p.srv), b.winner == null ? -1 : far ? 1 - b.winner : b.winner, ...two(p.right).map(i => seatOf(me, i)),
    ...(shot ? [me, seatOf(me, shot.to!), shot.serve ? 1 : 0, netZ(shot) < NET_H ? 1 : 0, KINDS.indexOf(shot.kind), way(shot.x0), way(shot.y0), way(shot.tx), way(shot.ty), th(shot.T), th(shot.h), th(shot.z0)] : [])];
}
export function badApply4(s: Bad, v: number[]): Bad {
  if ((v.length !== 6 && v.length !== 18) || !v.every(Number.isInteger)) return s;
  const me = s.seat!, far = me > 1, [sa, sb, srv, win, ra, rb] = v; const seat = (q: number) => q >= 0 && q <= 3;
  if (!seat(srv) || win < -1 || win > 1 || ra >> 1 !== 0 || rb >> 1 !== 1) return s;
  const i = (q: number) => fromSeat(me, q), winner = win < 0 ? null : ((far ? 1 - win : win) as Who);
  const n: Bad = { ...copy(s), score: far ? [sb, sa] : [sa, sb], server: side(i(srv)), winner, sh: null, pair: { ...copy(s).pair!, srv: i(srv), right: far ? [i(rb), i(ra)] : [i(ra), i(rb)] } };
  if (v.length === 6) {
    pairStand(n); const ours = n.score[0] > s.score[0];
    return { ...n, rally: 0, idleFrom: s.t, msg: winner === 0 ? 'You win the match!' : winner === 1 ? 'They win the match.' : ours ? 'Your point.' : 'Their point.' };
  }
  const [by, to, serve, dead, k, ...r] = v.slice(6), [x0, y0, tx, ty, T, h, z0] = r.map(x => x / 1000), kind = KINDS[k], way = (x: number) => (far ? 1 - x : x);
  if (!seat(by) || !seat(to) || by >> 1 === to >> 1 || !kind || T < 0.3 || T > 3) return s;
  n.sh = { x0: way(x0), y0: way(y0), tx: way(tx), ty: way(ty), t0: s.t, T, h, z0, kind, by: side(i(by)), who: i(by), to: i(to), serve: !!serve, dead: !!dead, cleared: !dead };
  const m = man(n, i(by)); m.x = n.sh.x0; m.y = n.sh.y0;
  return { ...n, last: kind, rally: s.rally + 1, msg: '' };
}
export const BAD_LIVE4 = {
  seats: 4,
  start: (_first: boolean, seat = 0): Bad => {
    const s: Bad = { ...badDoubles(), friend: true, seat }; const i = (q: number) => fromSeat(seat, q);
    s.pair = { ...s.pair!, srv: i(0), right: seat > 1 ? [i(2), i(0)] : [i(0), i(2)] }; s.server = side(s.pair.srv); pairStand(s);
    return { ...s, msg: s.pair.srv === 0 ? 'Your serve: pick a shot.' : s.server === 0 ? 'Your partner serves.' : 'They serve.' };
  },
  event: badEvent4, apply: badApply4,
  stand: (s: Bad) => [s.seat!, th(s.seat! > 1 ? 1 - s.me.x : s.me.x), th(s.seat! > 1 ? 1 - s.me.y : s.me.y)],
  at: (s: Bad, p: number[]): Bad => {
    if (p.length !== 3 || !(p[0] >= 0 && p[0] <= 3) || p[0] === s.seat) return s;
    const n = copy(s), i = fromSeat(s.seat!, p[0]), far = (s.seat! > 1), m = man(n, i); m.x = far ? 1 - p[1] / 1000 : p[1] / 1000; m.y = far ? 1 - p[2] / 1000 : p[2] / 1000; return n;
  },
};
