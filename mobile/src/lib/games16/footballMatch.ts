// R77 Football match: 5-a-side rules, ball and players, pure, no imports (test/footballMatch.test.ts). The penalty shoot-out is football.ts.
// The pitch is 1 wide and L long. You (team 0, players 0-4) attack y = 0; the other team (players 5-9) attacks y = L. 0 and 5 are the
// goalkeepers. There are boards round the pitch, so the ball bounces back instead of going out. You steer one player; your other players,
// both goalkeepers and the computer's team move by themselves. The computer always plays its best; its shots and passes can miss a little.
export type Team = 0 | 1;
export type P = { x: number; y: number };
export type Form = '1-2-1' | '2-2' | '3-1' | '1-1-2';
export type Plan = 'balanced' | 'press' | 'back';
/** auth: two phones only. True on the phone that decides about the ball (the team that last had it). */
export type FM = {
  t: number; clock: number; half: 1 | 2 | 3; score: [number, number]; winner: 0 | 1 | 2 | null; pl: P[]; run: P[]; ball: P; v: P; has: number | null; last: number;
  to: number | null; me: number; form: [Form, Form]; plan: [Plan, Plan]; freeze: number; held: number; press: number; down: number[]; air: number; think: number;
  first: Team; seed: number; msg: string; mode: 'solo' | 'pass' | 'live'; swapped: boolean; wait: boolean; auth: boolean; lunges: number; heard: number; ask: number | null; net: P[] | null;
};
export const L = 1.5, GOAL: [number, number] = [0.37, 0.63], HALF = 90, EXTRA = 45, TOUCH = 0.036, SAVE = 0.05;
export const RUN = 0.3, DRIBBLE = 0.25, KEEPER = 0.42, PASS = 0.95, SHOT = 1.25, BOX = 0.3, REACT = 0.18, SAFE = 0.5, FAST = 1.08;   // SAFE: nobody takes the ball straight back; FAST: the computer's team
/** Where the four outfield players stand: across the pitch, and how far from their own goal (0-1). */
export const FORMS: Record<Form, [number, number][]> = {
  '1-2-1': [[0.5, 0.26], [0.2, 0.5], [0.8, 0.5], [0.5, 0.74]], '2-2': [[0.3, 0.28], [0.7, 0.28], [0.3, 0.68], [0.7, 0.68]],
  '3-1': [[0.18, 0.32], [0.5, 0.25], [0.82, 0.32], [0.5, 0.7]], '1-1-2': [[0.5, 0.24], [0.5, 0.48], [0.25, 0.74], [0.75, 0.74]],
};
export const PLANS: Plan[] = ['balanced', 'press', 'back'];

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
const dist = (a: P, b: P) => Math.hypot(a.x - b.x, a.y - b.y);
export const teamOf = (i: number): Team => (i < 5 ? 0 : 1);
const goalY = (team: Team) => (team === 0 ? 0 : L);                     // the goal this team shoots at
const isKeeper = (i: number) => i % 5 === 0;
const out4 = (team: Team) => [1, 2, 3, 4].map(i => i + team * 5);
const rnd = (s: FM) => { s.seed = (s.seed * 1103515245 + 12345) % 2147483648; return s.seed / 2147483648 - 0.5; };
const nearest = (s: FM, ids: number[], p: P) => ids.reduce((b, i) => (dist(s.pl[i], p) < dist(s.pl[b], p) ? i : b), ids[0]);
const standing = (s: FM, i: number) => s.down[i] <= s.t;
/** How close the nearest opponent is to the straight line from a to b. */
export function lane(s: FM, a: P, b: P, team: Team, keeperToo = true): number {
  const dx = b.x - a.x, dy = b.y - a.y, len = dx * dx + dy * dy || 1e-9; let best = 9;
  for (const i of keeperToo ? [(1 - team) * 5, ...out4((1 - team) as Team)] : out4((1 - team) as Team)) {
    const q = clamp(((s.pl[i].x - a.x) * dx + (s.pl[i].y - a.y) * dy) / len, 0.05, 1); best = Math.min(best, dist(s.pl[i], { x: a.x + q * dx, y: a.y + q * dy }));
  }
  return best;
}
const home = (form: Form, n: number, team: Team): P => { const [x, d] = FORMS[form][n - 1]; return team === 0 ? { x, y: L * (1 - d) } : { x: 1 - x, y: L * d }; };

function kickoff(s: FM, team: Team): FM {
  const pl = Array.from({ length: 10 }, (_, i): P => {
    const tm = teamOf(i), n = i % 5; if (!n) return { x: 0.5, y: tm === 0 ? L - 0.05 : 0.05 };
    const h = home(s.form[tm], n, tm); return { x: h.x, y: tm === 0 ? Math.max(h.y, L / 2 + 0.06 + (L - h.y) * 0.06) : Math.min(h.y, L / 2 - 0.06 - h.y * 0.06) };
  });
  const taker = team * 5 + 4; pl[taker] = { x: 0.5, y: L / 2 + (team === 0 ? 0.02 : -0.02) };
  return { ...s, pl, run: pl.map(() => ({ x: 0, y: 0 })), ball: { ...pl[taker] }, v: { x: 0, y: 0 }, has: taker, last: taker, to: null, me: team === 0 ? taker : 4, freeze: s.t + 0.9, held: s.t, press: 0, down: Array(10).fill(0), air: 0, think: s.t + 1.2, auth: s.mode !== 'live' || team === 0, net: null };
}
export function fmNew(form: Form = '1-2-1', plan: Plan = 'balanced', mode: FM['mode'] = 'solo', seed = 7, first: Team = 0, theirs?: Form): FM {
  const all = Object.keys(FORMS) as Form[];
  return kickoff({ t: 0, clock: 0, half: 1, score: [0, 0], winner: null, form: [form, theirs ?? all[seed % all.length]], plan: [plan, 'balanced'], first, seed: seed % 2147483648, msg: first === 0 ? 'Your kick-off.' : 'Their kick-off.', mode, swapped: false, wait: false, lunges: 0, heard: -1, ask: null } as unknown as FM, first);
}
/** The same match seen from the other end: for the second person on this phone, and for the other phone. */
export function flip(s: FM): FM {
  const p = (a: P): P => ({ x: 1 - a.x, y: L - a.y }), v = (a: P): P => ({ x: -a.x, y: -a.y }), i = (n: number) => (n + 5) % 10, sw = <X,>(a: X[]) => [...a.slice(5), ...a.slice(0, 5)];
  const has = s.has == null ? null : i(s.has);
  return { ...s, pl: sw(s.pl).map(p), run: sw(s.run).map(v), down: sw(s.down), ball: p(s.ball), v: v(s.v), has, last: i(s.last), to: s.to == null ? null : i(s.to), score: [s.score[1], s.score[0]],
    winner: s.winner === 0 ? 1 : s.winner === 1 ? 0 : s.winner, form: [s.form[1], s.form[0]], plan: [s.plan[1], s.plan[0]], first: (1 - s.first) as Team, me: has != null && has < 5 ? has : 4, net: null };
}

// ---- the ball
function take(s: FM, i: number) {
  const before = teamOf(s.last); s.has = i; s.last = i; s.to = null; s.msg = ''; s.v = { x: 0, y: 0 }; s.held = s.t; s.press = 0; s.think = s.t + 0.25; s.ball = { ...s.pl[i] };
  if (teamOf(i) === 0) s.me = i; else if (before === 0 || s.me === 0) s.me = nearest(s, out4(0), s.ball);
  if (s.mode === 'live' && s.auth && teamOf(i) === 1) { s.auth = false; s.net = s.net?.slice(0, 5) ?? null; }      // the ball stays with the winner until the other phone says where it is
}
function kickTo(s: FM, p: P, speed: number, to: number | null) {
  const a = s.ball, d = dist(a, p) || 1e-6; s.v = { x: ((p.x - a.x) / d) * speed, y: ((p.y - a.y) / d) * speed }; const by = s.has!; s.down[by] = Math.max(s.down[by], s.t + 0.3); s.air = isKeeper(by) ? s.t + Math.min(0.7, (d / speed) * 0.75) : s.t + 0.1; s.has = null; s.to = to; s.press = 0; s.held = s.t;
}
/** How far a shot into the left (0) or right (1) corner would pass the goalkeeper. Below 0: saved or blocked. */
function open(s: FM, i: number, side: 0 | 1): number {
  const tm = teamOf(i), a = s.pl[i], b = { x: side ? GOAL[1] - 0.035 : GOAL[0] + 0.035, y: goalY(tm) }, k = s.pl[(1 - tm) * 5];
  if (lane(s, a, b, tm, false) < TOUCH + 0.012) return -1;
  const q = clamp((k.y - a.y) / (b.y - a.y || 1e-9), 0, 1), at = a.x + (b.x - a.x) * q, time = (dist(a, b) * q) / SHOT;
  return Math.abs(at - k.x) - Math.max(0, time - REACT) * KEEPER - SAVE;
}
function doShoot(s: FM, dir: number) {
  const i = s.has!, tm = teamOf(i), gy = goalY(tm), far = dist(s.ball, { x: 0.5, y: gy });
  const right = dir !== 0 ? dir > 0 : open(s, i, 1) > open(s, i, 0); const x = (right ? GOAL[1] - 0.035 : GOAL[0] + 0.035) + rnd(s) * (0.05 + far * 0.2 + Math.min(0.1, s.press * 0.3));
  kickTo(s, { x, y: gy }, SHOT, null);
}
/** The best team-mate to pass to: free, in front, and where the player is being steered. */
export function target(s: FM, i: number, dx = 0, dy = 0): number {
  const tm = teamOf(i), up = tm === 0 ? -1 : 1; let best = -1, val = -99;
  for (const j of out4(tm)) {
    if (j === i) continue; const d = dist(s.pl[i], s.pl[j]); if (d < 0.08) continue; const l = Math.min(0.14, lane(s, s.pl[i], s.pl[j], tm));
    const w = l * 9 + (s.pl[j].y - s.pl[i].y) * up * 0.9 - Math.abs(d - 0.4) * 0.5 + (dx || dy ? ((s.pl[j].x - s.pl[i].x) * dx + (s.pl[j].y - s.pl[i].y) * dy) / d * 2.4 : 0); if (w > val) { val = w; best = j; }
  }
  return best;
}
function doPass(s: FM, dx = 0, dy = 0) {
  const i = s.has!, j = target(s, i, dx, dy); if (j < 0) return; const d = dist(s.pl[i], s.pl[j]), w = d / PASS;
  kickTo(s, { x: clamp(s.pl[j].x + s.run[j].x * w + rnd(s) * 0.03, 0.03, 0.97), y: clamp(s.pl[j].y + s.run[j].y * w + rnd(s) * 0.03, 0.04, L - 0.04) }, PASS * clamp(0.75 + d * 0.5, 0.8, 1.2), j);
  if (teamOf(j) === 0) s.me = j;
}
const copy = (s: FM): FM => ({ ...s, pl: s.pl.map(p => ({ ...p })), run: s.run.map(p => ({ ...p })), ball: { ...s.ball }, v: { ...s.v }, down: [...s.down], score: [...s.score], net: s.net });
const canKick = (s: FM) => s.winner == null && !s.wait && s.t >= s.freeze && s.has === s.me && s.auth;

export type Act = 'pass' | 'shoot' | 'tackle' | 'switch';
/** A button. dx, dy: where the player is being steered. Anything that isn't possible now changes nothing. */
export function act(s0: FM, a: Act, dx = 0, dy = 0): FM {
  if (s0.winner != null || s0.wait || s0.t < s0.freeze) return s0;
  if (a === 'pass' || a === 'shoot') { if (!canKick(s0)) return s0; const s = copy(s0); s.msg = ''; if (a === 'pass') doPass(s, dx, dy); else doShoot(s, Math.abs(dx) > 0.2 ? dx : 0); return s; }
  if (s0.has != null && s0.has < 5) return s0;
  const s = copy(s0);
  if (a === 'switch') { const others = out4(0).filter(i => i !== s.me); s.me = nearest(s, others, s.ball); return s; }
  if (!standing(s, s.me)) return s0;
  if (!s.auth) { s.lunges++; return s; }
  lunge(s, s.me); return s;
}
/** A sliding tackle: wins the ball when close enough, otherwise the player is on the ground for a moment. */
function lunge(s: FM, i: number) {
  const c = s.has; if (c != null && teamOf(c) !== teamOf(i) && !isKeeper(c) && s.t - s.held > SAFE && dist(s.pl[i], s.pl[c]) < 0.07) { s.down[c] = s.t + 0.7; take(s, i); s.msg = teamOf(i) === 0 ? 'Won the ball!' : 'They won the ball.'; }
  else s.down[i] = s.t + 0.6;
}

// ---- moving
function go(s: FM, i: number, to: P, speed: number, dt: number) {
  const d = dist(s.pl[i], to); if (!standing(s, i) || d < 0.006) { s.run[i] = { x: 0, y: 0 }; return; }
  const v = Math.min(speed, d / dt); steer(s, i, (to.x - s.pl[i].x) / d, (to.y - s.pl[i].y) / d, v, dt);
}
function steer(s: FM, i: number, dx: number, dy: number, v: number, dt: number) {
  if (!standing(s, i)) { s.run[i] = { x: 0, y: 0 }; return; }
  if (i > 4 && s.mode !== 'live') v *= FAST;
  s.run[i] = { x: dx * v, y: dy * v }; s.pl[i] = { x: clamp(s.pl[i].x + dx * v * dt, 0.02, 0.98), y: clamp(s.pl[i].y + dy * v * dt, 0.03, L - 0.03) };
}
/** Where an outfield player wants to be: the formation, moved with the ball and by the team's plan. */
function spot(s: FM, i: number): P {
  const tm = teamOf(i), h = home(s.form[tm], i % 5, tm), up = tm === 0 ? -1 : 1, ours = (s.has != null ? teamOf(s.has) : teamOf(s.last)) === tm;
  const plan = s.plan[tm] === 'press' ? 0.1 : s.plan[tm] === 'back' ? -0.12 : 0; const by = (s.ball.y - L / 2) * 0.45;
  return { x: clamp(h.x + (s.ball.x - 0.5) * (ours ? 0.12 : 0.4), 0.06, 0.94), y: clamp(h.y + by + up * ((ours ? 0.12 : -0.06) + plan), 0.12, L - 0.12) };
}
function keep(s: FM, i: number, dt: number) {
  const tm = teamOf(i), y = s.pl[i].y, coming = s.has == null && (tm === 0 ? s.v.y > 0.3 : s.v.y < -0.3);
  const q = coming ? (y - s.ball.y) / s.v.y : 0; const x = q > 0 ? s.ball.x + s.v.x * q : 0.5;
  if (s.has == null && !coming && Math.abs(s.ball.y - y) < BOX * 0.7 && Math.hypot(s.v.x, s.v.y) < 0.5) return go(s, i, s.ball, KEEPER, dt);
  if (coming && s.t - s.held < REACT) { s.run[i] = { x: 0, y: 0 }; return; }                    // a goalkeeper needs a moment to see the shot, like a person
  if (coming) return go(s, i, { x: clamp(x, GOAL[0] - 0.02, GOAL[1] + 0.02), y: s.pl[i].y }, KEEPER, dt);
  const gy = goalY((1 - tm) as Team), d = Math.hypot(s.ball.x - 0.5, s.ball.y - gy) || 1, o = clamp(0.16 - d * 0.12, 0.05, 0.12);   // between the ball and the goal, further out when the ball is near
  go(s, i, { x: 0.5 + ((s.ball.x - 0.5) / d) * o * 1.4, y: gy + ((s.ball.y - gy) / d) * o + (tm === 0 ? -0.02 : 0.02) }, KEEPER, dt);
}
/** The computer with the ball: shoot when there is a chance, pass when pressed, otherwise dribble at the goal and round people. */
function carry(s: FM, i: number, dt: number) {
  const tm = teamOf(i), up = tm === 0 ? -1 : 1, me = s.pl[i], g = { x: 0.5, y: goalY(tm) - up * 0.16 }, wide = Math.abs(me.x - 0.5);
  if (isKeeper(i)) { if (s.t - s.held > 0.8) doPass(s); return; }
  if (s.t >= s.think) {
    s.think = s.t + 0.22; const d = Math.hypot(me.x - 0.5, me.y - goalY(tm)), free = Math.max(open(s, i, 0), open(s, i, 1)), near = Math.min(...out4((1 - tm) as Team).map(j => dist(s.pl[j], me)));
    if ((d < 0.5 && free > -0.015) || (d < 0.2 && wide < 0.15)) return doShoot(s, 0);
    if (near < 0.12 || s.t - s.held > 2.2 || (d < 0.5 && wide > 0.24)) { const j = target(s, i); if (j >= 0 && lane(s, me, s.pl[j], tm) > 0.055) return doPass(s); }
  }
  let dx = g.x - me.x, dy = g.y - me.y; const d = Math.hypot(dx, dy) || 1; dx /= d; dy /= d;
  for (const j of out4((1 - tm) as Team)) { const r = dist(s.pl[j], me), ahead = (s.pl[j].y - me.y) * up; if (r < 0.2 && ahead > -0.04) { const side = me.x >= s.pl[j].x ? 1 : -1; dx += side * (0.2 - r) * 6; } }
  const n = Math.hypot(dx, dy) || 1; steer(s, i, dx / n, dy / n, DRIBBLE, dt);
}
/** Everybody of these teams who isn't steered by a person and doesn't have the ball. */
function others(s: FM, teams: Team[], dt: number) {
  for (const tm of teams) {
    const loose = s.has == null, theirs = s.has != null && teamOf(s.has) !== tm, ids = out4(tm).filter(i => i !== s.has && !(tm === 0 && i === s.me));
    const want = loose ? { x: s.ball.x + s.v.x * 0.35, y: s.ball.y + s.v.y * 0.35 } : s.ball; const chase = new Set<number>();
    if (loose && s.to != null && ids.includes(s.to)) chase.add(s.to); else if (loose || theirs) { const free = ids.filter(i => standing(s, i)); if (free.length) chase.add(nearest(s, free, want)); }
    if (theirs && s.plan[tm] === 'press') { const more = ids.filter(i => !chase.has(i)); if (more.length) chase.add(nearest(s, more, want)); }
    for (const i of ids) go(s, i, chase.has(i) ? want : spot(s, i), chase.has(i) ? RUN : RUN * 0.85, dt);
  }
}
function roll(s: FM, dt: number) {
  const a = { ...s.ball }; s.ball = { x: a.x + s.v.x * dt, y: a.y + s.v.y * dt }; const f = Math.exp(-0.75 * dt); s.v = { x: s.v.x * f, y: s.v.y * f };
  // a catch on the way, so that a fast ball never jumps past a player
  const dx = s.ball.x - a.x, dy = s.ball.y - a.y, len = dx * dx + dy * dy || 1e-9; let who = -1, at = 9; const alone = s.half === 3 && s.clock > EXTRA;
  for (let i = 0; i < 10; i++) {
    if (!standing(s, i) || s.t < s.air || (isKeeper(i) && alone)) continue;   // a goalkeeper's long ball flies over everybody at first
    const q = clamp(((s.pl[i].x - a.x) * dx + (s.pl[i].y - a.y) * dy) / len, 0, 1);
    const d = dist(s.pl[i], { x: a.x + q * dx, y: a.y + q * dy }); if (d < (isKeeper(i) ? SAVE : TOUCH) && q + d < at) { at = q + d; who = i; }
  }
  if (who >= 0) { const saved = isKeeper(who) && s.to == null && teamOf(s.last) !== teamOf(who); take(s, who); if (saved) s.msg = who === 0 ? 'Saved by your keeper!' : 'Their keeper saves it!'; return; }
  for (const tm of [0, 1] as Team[]) {
    const y = goalY(tm); if (tm === 0 ? s.ball.y > 0 : s.ball.y < L) continue; const x = a.x + (dy ? ((y - a.y) / dy) * dx : 0);
    if (x > GOAL[0] && x < GOAL[1]) return goal(s, tm);
    s.ball.y = y === 0 ? 0.004 : L - 0.004; s.v.y *= -0.55;
  }
  if (s.ball.x < 0 || s.ball.x > 1) { s.ball.x = s.ball.x < 0 ? 0.004 : 0.996; s.v.x *= -0.6; }
}
function goal(s: FM, tm: Team) {
  s.score[tm]++; if (s.half === 3) { finish(s); return; }
  Object.assign(s, kickoff(s, (1 - tm) as Team)); s.msg = tm === 0 ? 'GOAL!' : 'They score.'; s.freeze = s.t + 1.6;
}
function finish(s: FM) { const [a, b] = s.score; s.winner = a > b ? 0 : b > a ? 1 : 2; s.msg = s.winner === 0 ? 'You win the match!' : s.winner === 1 ? 'They win the match.' : 'A draw.'; }
function whistle(s: FM) {
  if (s.half === 1) {
    Object.assign(s, { half: 2, clock: 0 }); Object.assign(s, kickoff(s, (1 - s.first) as Team)); s.msg = 'Second half.';
    if (s.mode === 'pass') Object.assign(s, flip(s), { swapped: true, wait: true, msg: 'Half-time. Pass the phone.' });
  } else if (s.mode === 'live' && s.score[0] === s.score[1]) { Object.assign(s, { half: 3, clock: 0 }); Object.assign(s, kickoff(s, s.first)); s.msg = 'Extra time: the next goal wins.'; }
  else finish(s);
}
/** The second person is ready. */
export const ready = (s: FM): FM => (s.wait ? { ...s, wait: false, freeze: s.t + 0.9, msg: s.has != null && s.has < 5 ? 'Your kick-off.' : 'Their kick-off.' } : s);

/** Moves the match on. mx, my: where you steer your player (-1 to 1). */
export function step(s0: FM, dt: number, mx = 0, my = 0): FM {
  if (s0.winner != null || s0.wait) return s0;
  const s = copy(s0); s.t += dt; if (s.t < s.freeze) return s;
  const m = Math.hypot(mx, my), dx = m > 1 ? mx / m : mx, dy = m > 1 ? my / m : my; const mine = s.has === s.me;
  if (isKeeper(s.me)) { if (s.auth && s.t - s.held > 3) doPass(s); } else if (!m && s.has == null && s.to === s.me) go(s, s.me, { x: s.ball.x + s.v.x * 0.3, y: s.ball.y + s.v.y * 0.3 }, RUN, dt);   // not steered: runs to meet a pass
  else steer(s, s.me, dx, dy, mine ? DRIBBLE : RUN, dt);
  if (!s.auth) { others(s, [0], dt); follow(s, dt); s.clock += dt; return s; }                  // two phones: the other phone decides about the ball
  if (s.ask != null) { const i = s.ask; s.ask = null; if (s.has != null && s.has < 5 && standing(s, i)) lunge(s, i); }
  if (s.mode === 'live') follow(s, dt); else others(s, [1], dt);
  others(s, [0], dt);
  if (s.has !== 0) keep(s, 0, dt); if (s.has !== 5) keep(s, 5, dt);
  if (s.has != null && teamOf(s.has) === 1 && s.mode !== 'live') carry(s, s.has, dt);
  else if (s.has != null && teamOf(s.has) === 0 && s.has !== s.me) s.me = s.has;
  if (s.has != null && isKeeper(s.has)) for (const i of out4((1 - teamOf(s.has)) as Team)) {     // nobody crowds a goalkeeper who holds the ball
    const k = s.pl[s.has], d = dist(s.pl[i], k) || 1e-6; if (d < 0.24) s.pl[i] = { x: clamp(k.x + ((s.pl[i].x - k.x) / d) * 0.24, 0.02, 0.98), y: clamp(k.y + ((s.pl[i].y - k.y) / d) * 0.24, 0.03, L - 0.03) };
  }
  if (s.has != null) {
    const c = s.has, tm = teamOf(c); s.ball = { x: clamp(s.pl[c].x + s.run[c].x * 0.06, 0.01, 0.99), y: clamp(s.pl[c].y + s.run[c].y * 0.06, 0.01, L - 0.01) };
    const by = out4((1 - tm) as Team).filter(i => standing(s, i)); const n = by.length ? nearest(s, by, s.pl[c]) : -1;
    if (n >= 0 && !isKeeper(c) && s.t - s.held > SAFE && dist(s.pl[n], s.pl[c]) < 0.05) { s.press += dt; if (s.press > 0.45) { s.down[c] = s.t + 0.7; take(s, n); s.msg = tm === 0 ? 'They won the ball.' : 'Won the ball!'; } } else s.press = Math.max(0, s.press - dt * 2);
    if (s.mode !== 'live' && tm === 0 && n >= 0 && s.has === c && s.t >= s.think && dist(s.pl[n], s.pl[c]) < 0.08) { s.think = s.t + 0.5; if (rnd(s) > 0.1) lunge(s, n); }
  } else roll(s, dt);
  if (s.winner == null && s.t >= s.freeze) { s.clock += dt; if (s.half < 3 && s.clock >= HALF) whistle(s); }
  return s;
}
/** Plays a whole match without a screen (tests). */
export function simulate(you: (s: FM) => { x: number; y: number; act?: Act }, seed = 7, mode: FM['mode'] = 'solo', form: Form = '1-2-1'): FM {
  let s = fmNew(form, 'balanced', mode, seed);
  for (let i = 0; i < 60 * 600 && s.winner == null; i++) { if (s.wait) s = ready(s); const a = you(s); if (a.act) s = act(s, a.act, a.x, a.y); s = step(s, 1 / 60, a.x, a.y); }
  return s;
}

// ---- two phones (useGameLink.ts): the phone whose team last had the ball decides; it hands over when the other team wins the ball. In thousandths.
const th = (v: number) => Math.round(v * 1000), un = (v: number) => v / 1000;
function follow(s: FM, dt: number) {
  if (!s.net) return; const k = Math.min(1, dt * 9); const near = (a: P, p: P): P => ({ x: a.x + (p.x - a.x) * k, y: a.y + (p.y - a.y) * k });
  s.net.slice(0, 5).forEach((p, n) => { if (s.auth && n === 0) return; const a = s.pl[n + 5], to = near(a, p); s.run[n + 5] = { x: (to.x - a.x) / dt, y: (to.y - a.y) / dt }; s.pl[n + 5] = to; });
  if (!s.auth && s.net[5]) s.ball = near(s.ball, s.net[5]);
}
/** What the other phone must hear about. Every message is the whole match, so a lost one does no harm. Null: nothing. */
export function fmEvent(a: FM, b: FM): number[] | null {
  if (!a.auth || (b.auth && a.score[0] === b.score[0] && a.score[1] === b.score[1] && a.half === b.half && a.winner === b.winner)) return null;
  return [...b.score, b.half, Math.min(600_000, th(b.clock)), b.auth ? 0 : 1, b.winner ?? -1, b.has ?? -1, b.last, th(Math.max(0, b.freeze - b.t)), ...[b.ball, b.v, ...b.pl].flatMap(p => [th(p.x), th(p.y)])];
}
/** The other phone's message, turned round. Anything malformed changes nothing. */
export function fmApply(s: FM, v: number[]): FM {
  const whole = (n: number, lo: number, hi: number) => Number.isInteger(n) && n >= lo && n <= hi;
  if (v.length !== 33 || !v.every(Number.isFinite) || !whole(v[0], 0, 99) || !whole(v[1], 0, 99) || !whole(v[2], 1, 3) || !whole(v[5], -1, 1) || !whole(v[6], -1, 9) || !whole(v[7], 0, 9) || v[8] < 0 || v[8] > 3000) return s;
  const pt = (n: number): P => ({ x: un(v[n]), y: un(v[n + 1]) }), pl = Array.from({ length: 10 }, (_, i) => pt(13 + i * 2)); if (pl.some(p => p.x < 0 || p.x > 1 || p.y < 0 || p.y > L)) return s;
  const [b, speed] = [pt(9), pt(11)]; if (b.x < -0.1 || b.x > 1.1 || b.y < -0.1 || b.y > L + 0.1 || Math.hypot(speed.x, speed.y) > 2 || v[3] < 0 || v[3] > 600_000) return s;
  const f = flip({ ...s, score: [v[0], v[1]], half: v[2] as FM['half'], clock: un(v[3]), winner: v[5] < 0 ? null : (v[5] as Team), has: v[6] < 0 ? null : v[6], last: v[7], to: null, ball: b, v: speed, pl, run: pl.map(() => ({ x: 0, y: 0 })) });
  const mine = f.score[0] > s.score[0], theirs = f.score[1] > s.score[1];
  return { ...f, form: s.form, plan: s.plan, first: s.first, auth: v[4] === 1, heard: -1, ask: null, freeze: s.t + un(v[8]), held: s.t, press: 0, down: Array(10).fill(0), think: s.t, me: f.has != null && f.has < 5 ? f.has : s.me || 4,
    msg: f.winner != null ? (f.winner === 0 ? 'You win the match!' : 'They win the match.') : mine ? 'GOAL!' : theirs ? 'They score.' : f.half !== s.half ? (f.half === 2 ? 'Second half.' : 'Extra time: the next goal wins.') : v[4] === 1 ? 'Won the ball!' : s.msg };
}
/** For useLiveGame. */
export const FM_LIVE = {
  server: true,   // in a competition
  start: (iServe: boolean): FM => fmNew('1-2-1', 'balanced', 'live', 7, iServe ? 0 : 1, '1-2-1'), event: fmEvent, apply: fmApply,
  /** 1, my five players and the ball (this phone decides), or 0, my five players, the one I steer and how many tackles I have tried. */
  stand: (s: FM) => [s.auth ? 1 : 0, ...[...s.pl.slice(0, 5), ...(s.auth ? [s.ball] : [])].flatMap(p => [th(p.x), th(p.y)]), ...(s.auth ? [] : [s.me, s.lunges])],
  at: (s: FM, p: number[]): FM => {
    if (p.length !== 13 || !p.every(Number.isFinite) || (p[0] === 1 && s.auth)) return s;                     // both can't decide: that one was sent before the ball changed hands
    const pt = (n: number): P => ({ x: clamp(1 - un(p[n]), 0, 1), y: clamp(L - un(p[n + 1]), 0, L) }), net = [1, 3, 5, 7, 9].map(pt);
    if (p[0] === 1) return { ...s, net: [...net, pt(11)] }; if (!s.auth) return { ...s, net };
    const i = p[11] + 5; return { ...s, net, heard: p[12], ask: s.heard >= 0 && p[12] > s.heard && i > 5 && i < 10 && Number.isInteger(i) ? i : s.ask };   // the first count after I get the ball is only where to count from; the tackle itself happens in step()
  },
};

// ---- a competition: the server plays the match (backend game_rules/football_ref.py). This phone steers, and draws what the server says.
/** The server's picture, turned round for seat 1. An older one, or anything malformed, changes nothing. heard: the server's time of the last one. */
export function fmSee(s: FM, v: unknown, seat: number): FM {
  if (!Array.isArray(v) || v.length !== 53 || !v.every(Number.isInteger) || (v[0] < s.heard && v[0] > s.heard - 3000)) return s;   // much older: the server went back a few seconds after a restart
  const pt = (n: number): P => ({ x: un(v[n]), y: un(v[n + 1]) }), all = Object.keys(FORMS) as Form[], t = un(v[0]);
  const seen: FM = { ...s, t, score: [v[4], v[5]], half: v[6], clock: un(v[7]), winner: v[8] < 0 ? null : v[8], has: v[9] < 0 ? null : v[9], last: v[10], freeze: t + un(v[13]), air: v[14] ? t + 0.1 : 0, ball: pt(15), v: pt(17),
    pl: Array.from({ length: 10 }, (_, i) => pt(19 + i * 2)), run: s.run, down: v.slice(39, 49).map((d: number) => (d ? t + 0.6 : 0)), form: [all[v[49]], all[v[50]]], plan: [PLANS[v[51]], PLANS[v[52]]] };
  const n = seat ? { ...flip(seen), run: s.run } : seen, jump = s.heard < 0 || v[0] < s.heard || n.half !== s.half || n.score[0] + n.score[1] !== s.score[0] + s.score[1];   // a new kick-off: everybody is at once where they belong
  const msg = n.winner != null ? (n.winner === 0 ? 'You win the match!' : 'They win the match.') : !v[1] ? 'Waiting for the other player.' : n.score[0] > s.score[0] ? 'GOAL!' : n.score[1] > s.score[1] ? 'They score.' : n.half !== s.half ? (n.half === 2 ? 'Second half.' : 'Extra time: the next goal wins.') : n.t < n.freeze && s.msg !== 'Waiting for the other player.' ? s.msg : '';
  return { ...n, me: v[11 + seat] - seat * 5, form: [s.form[0], n.form[1]], plan: [s.plan[0], n.plan[1]], heard: v[0], net: [...n.pl, n.ball], pl: jump ? n.pl : s.pl, ball: jump ? n.ball : s.ball, msg };
}
/** Between two pictures: my player runs at once, everybody else runs to where the server says they are. */
export function fmGlide(s: FM, dt: number, mx = 0, my = 0): FM {
  if (!s.net || s.winner != null) return s; const t = s.t + dt; if (t < s.freeze || s.msg === 'Waiting for the other player.') return { ...s, t };
  const m = Math.max(1, Math.hypot(mx, my)), v = s.has === s.me ? DRIBBLE : RUN, mine = standing(s, s.me) && !isKeeper(s.me), k = Math.min(1, dt * 9);
  const net = s.net.map((p, i) => (i === 10 && s.has == null ? { x: p.x + s.v.x * dt, y: p.y + s.v.y * dt } : p));            // a kicked ball flies on
  const pl = s.pl.map((p, i) => { const own = i === s.me && mine, q = own ? Math.min(1, dt * 3) : k, a = own ? { x: p.x + (mx / m) * v * dt, y: p.y + (my / m) * v * dt } : p; return { x: clamp(a.x + (net[i].x - a.x) * q, 0, 1), y: clamp(a.y + (net[i].y - a.y) * q, 0, L) }; });
  const run = pl.map((p, i) => ({ x: (p.x - s.pl[i].x) / dt, y: (p.y - s.pl[i].y) / dt })), c = s.has;
  const ball = c != null ? { x: pl[c].x + run[c].x * 0.06, y: pl[c].y + run[c].y * 0.06 } : { x: s.ball.x + s.v.x * dt + (net[10].x - s.ball.x - s.v.x * dt) * k, y: s.ball.y + s.v.y * dt + (net[10].y - s.ball.y - s.v.y * dt) * k };
  return { ...s, t, clock: s.clock + dt, net, pl, run, ball };
}
/** What the phone sends: the count, the stick, a button (0: none), formation and plan. */
export const fmSteer = (s: FM, k: number, x: number, y: number, a?: Act): number[] => { const m = Math.max(1, Math.hypot(x, y)); return [k, th(x / m), th(y / m), a ? ['pass', 'shoot', 'tackle', 'switch'].indexOf(a) + 1 : 0, Object.keys(FORMS).indexOf(s.form[0]), PLANS.indexOf(s.plan[0])]; };
