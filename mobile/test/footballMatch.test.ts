// R77 Football match: rules, the computer's team, formations, two people on one phone, and two phones.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { act, BOX, DRIBBLE, EXTRA, flip, fmApply, fmEvent, fmGlide, fmNew, fmSee, fmSteer, FM_LIVE, FORMS, GOAL, HALF, KEEPER, L, PASS, REACT, ready, RUN, SAFE, SAVE, SHOT, simulate, step, target, TOUCH, type Act, type FM, type Form } from '../src/lib/games16/footballMatch.ts';

const run = (s: FM, sec: number, x = 0, y = 0) => { for (let i = 0; i < sec * 60; i++) s = step(s, 1 / 60, x, y); return s; };
const kicked = () => run(fmNew(), 1);                                                                  // after the kick-off whistle
const alone = (s: FM, x: number, y: number): FM => ({ ...s, has: 4, me: 4, ball: { x, y }, pl: s.pl.map((p, i) => (i === 4 ? { x, y } : i > 5 ? { x: 0.05, y: 1.4 } : p)) });
/** A quick player: shoots near the goal, passes when pressed, chases the ball. */
export const player = (s: FM): { x: number; y: number; act?: Act } => {
  const m = s.pl[s.me];
  if (s.has === s.me) { const near = Math.min(...[6, 7, 8, 9].map(i => Math.hypot(s.pl[i].x - m.x, s.pl[i].y - m.y)));
    return Math.hypot(m.x - 0.5, m.y) < 0.42 ? { x: s.pl[5].x < 0.5 ? 1 : -1, y: -0.1, act: 'shoot' } : near < 0.1 || s.me === 0 ? { x: 0, y: -1, act: 'pass' } : { x: 0.5 - m.x, y: -1 }; }
  const dx = s.ball.x - m.x, dy = s.ball.y - m.y, d = Math.hypot(dx, dy) || 1; return { x: dx / d, y: dy / d, act: d < 0.06 && s.has != null && s.has > 5 ? 'tackle' : undefined };
};

test('dribble: the ball goes where the player with it is steered', () => {
  const s = alone(kicked(), 0.5, 0.9), n = run(s, 0.5, 1, 0);
  assert.equal(n.has, 4); assert.ok(n.pl[4].x > s.pl[4].x + 0.08); assert.ok(Math.hypot(n.ball.x - n.pl[4].x, n.ball.y - n.pl[4].y) < 0.05);
});
test('pass: it goes to the team-mate in the direction you steer, who then is yours', () => {
  const s = alone(kicked(), 0.5, 0.9); const left = target(s, 4, -1, 0), right = target(s, 4, 1, 0);
  assert.ok(s.pl[left].x < s.pl[right].x); const p = act(s, 'pass', 1, 0); assert.equal(p.has, null); assert.equal(p.me, right);
  let n = p; for (let i = 0; i < 180 && n.has == null; i++) n = step(n, 1 / 60); assert.equal(n.has, right);
});
test('shoot: a free shot into the corner is a goal, and the other team kicks off', () => {
  let s = alone(kicked(), 0.5, 0.35); s = { ...s, pl: s.pl.map((p, i) => (i === 5 ? { x: 0.38, y: 0.06 } : p)), seed: 1 }; let n = act(s, 'shoot', 1, 0); assert.equal(n.has, null);
  for (let i = 0; i < 90 && !n.score[0]; i++) n = step(n, 1 / 60); assert.deepEqual(n.score, [1, 0]); assert.equal(n.has, 9); assert.equal(n.msg, 'GOAL!');
});
test('the goalkeeper saves a shot straight at them, and holds the ball in peace', () => {
  let n: FM = { ...alone(kicked(), 0.5, 0.5), has: null, v: { x: 0, y: -1.2 }, held: 0 }; n = { ...n, pl: n.pl.map((p, i) => (i === 5 ? { x: 0.5, y: 0.08 } : i === 4 ? { x: 0.5, y: 0.6 } : p)) };
  for (let i = 0; i < 60 && n.has == null; i++) n = step(n, 1 / 60); assert.equal(n.has, 5); assert.deepEqual(n.score, [0, 0]);
});
test('tackle: wins the ball when close; from far away you are on the ground for a moment', () => {
  const s0 = kicked(); const put = (gap: number): FM => ({ ...s0, has: 8, last: 8, me: 2, ball: { x: 0.5, y: 0.8 }, pl: s0.pl.map((p, i) => (i === 8 ? { x: 0.5, y: 0.8 } : i === 2 ? { x: 0.5, y: 0.8 + gap } : p)) });
  assert.equal(act(put(0.05), 'tackle').has, 2); const miss = act(put(0.2), 'tackle'); assert.equal(miss.has, 8); assert.ok(miss.down[2] > miss.t);
});
test('a button that means nothing now changes nothing', () => {
  const s = fmNew(); assert.equal(act(s, 'shoot'), s); const k = kicked(); assert.equal(act({ ...k, has: 4, me: 4 }, 'tackle').has, 4);
  const theirs: FM = { ...k, has: 8, last: 8 }; assert.equal(act(theirs, 'pass'), theirs);
});
test('every formation is a different team of four in front of the goalkeeper', () => {
  const all = Object.keys(FORMS) as Form[]; assert.equal(all.length, 4);
  const at = all.map(f => { const s = fmNew(f, 'balanced', 'solo', 4, 1); assert.ok(s.pl.slice(0, 5).every(p => p.y > L / 2 && p.y < L && p.x > 0 && p.x < 1), f); return JSON.stringify(run(s, 3).pl.slice(1, 5).map(p => p.x.toFixed(1))); });
  assert.equal(new Set(at).size, 4);
});
test('the plan moves the team: Press stands higher than Stay back', () => {
  const y = (plan: 'press' | 'back') => { const s = { ...fmNew('2-2', plan), has: 8, last: 8, me: 4, freeze: 0, think: 99, down: [0, 0, 0, 0, 0, 0, 0, 0, 99, 0] } as FM; const n = run(s, 0.4); return n.pl.slice(1, 5).reduce((a, p) => a + p.y, 0); };
  assert.ok(y('press') < y('back') - 0.02);
});
test('a match is two halves and always ends; the computer beats somebody who never moves', () => {
  let lost = 0, won = 0; for (let k = 1; k <= 8; k++) { const s = simulate(() => ({ x: 0, y: 0 }), k * 7919); assert.notEqual(s.winner, null); assert.ok(s.half === 2 && s.clock >= HALF); if (s.winner === 1) lost++; if (s.winner === 0) won++; }
  assert.equal(won, 0); assert.ok(lost >= 5, `${lost} of 8`);
});
/** The same player with a person's reactions: sees the match a quarter of a second late and decides four times a second. */
const person = () => { const seen: FM[] = []; let a: ReturnType<typeof player> = { x: 0, y: 0 }, n = 0, pressed = -99;
  return (s: FM) => { seen.push(s); const old = seen.length > 15 ? seen.shift()! : seen[0]; if (n++ % 15) return { x: a.x, y: a.y }; a = player(old); if (a.act && n - pressed > 24) { pressed = n; return a; } return { x: a.x, y: a.y }; }; };
test('a person can win and can lose against the computer', () => {
  const won = Array.from({ length: 24 }, (_, k) => simulate(person(), (k + 1) * 104729 + 5).winner); const n = (w: number) => won.filter(x => x === w).length;
  assert.ok(n(0) >= 4 && n(1) >= 4, `won ${n(0)}, lost ${n(1)} of 24`);
});
test('two people, one phone: at half-time the pitch turns round and waits for the second person', () => {
  let s = fmNew('2-2', 'balanced', 'pass', 3, 0, '3-1'); s = { ...s, clock: HALF - 0.01, score: [2, 1], freeze: 0 }; const n = run(s, 0.1);
  assert.ok(n.wait && n.swapped); assert.deepEqual(n.score, [1, 2]); assert.equal(n.form[0], '3-1'); assert.equal(step(n, 1), n); assert.equal(ready(n).wait, false);
  assert.deepEqual(flip(flip(n)).pl.map(p => p.x.toFixed(6)), n.pl.map(p => p.x.toFixed(6)));
});
test('two phones: a late connection, one match, the same score on both', () => {
  for (const seed of [0, 1]) {
    const g = [FM_LIVE.start(seed === 0), FM_LIVE.start(seed === 1)]; const post: { at: number; to: number; v?: number[]; p?: number[] }[] = []; let i = 0, changes = 0;
    for (; i < 60 * 420 && (g[0].winner == null || g[1].winner == null); i++) {
      for (const m of post.filter(m => m.at <= i)) { post.splice(post.indexOf(m), 1); g[m.to] = m.v ? FM_LIVE.apply(g[m.to], m.v) : FM_LIVE.at(g[m.to], m.p!); }
      assert.ok(!(g[0].auth && g[1].auth), 'never two phones deciding');
      for (const w of [0, 1]) { const was = g[w], a = player(was); let n = a.act ? act(was, a.act, a.x, a.y) : was; n = step(n, 1 / 60, a.x, a.y); const ev = FM_LIVE.event(was, n); g[w] = n; if (ev) { changes++; assert.ok(JSON.stringify({ n: 99999, v: ev }).length < 400); post.push({ at: i + 8, to: 1 - w, v: ev }); } if (i % 12 === w) post.push({ at: i + 8, to: 1 - w, p: FM_LIVE.stand(n) }); }
    }
    assert.ok(changes > 5); assert.deepEqual(g[0].score, [...g[1].score].reverse()); assert.deepEqual([g[0].winner, g[1].winner].sort(), [0, 1], 'one wins, one loses');
  }
});
test('two phones: a lost ball stays with the winner until the other phone answers; an old message is neither a ball nor a tackle', () => {
  const s0 = run(FM_LIVE.start(true), 1), they = FM_LIVE.start(false); let s: FM = { ...s0, pl: s0.pl.map((p, i) => (i === 7 ? { x: 0.5, y: 0.75 } : p)) };
  s = FM_LIVE.at(s, FM_LIVE.stand({ ...they, pl: they.pl.map((p, i) => (i === 2 ? { x: 0.5, y: 0.75 } : p)) }));
  for (let i = 0; i < 180 && s.auth; i++) s = step(s, 1 / 60); assert.equal(s.auth, false); const won = { ...s.ball };
  for (let i = 0; i < 30; i++) { s = step(s, 1 / 60); assert.ok(Math.hypot(s.ball.x - won.x, s.ball.y - won.y) < 0.05, `${s.ball.x}, ${s.ball.y}`); }
  const mine = run(FM_LIVE.start(true), 1), old = FM_LIVE.stand({ ...FM_LIVE.start(false), auth: true }); assert.equal(FM_LIVE.at(mine, old), mine);
  const say = (lunges: number) => FM_LIVE.stand({ ...they, lunges, me: 3 }); const a = FM_LIVE.at(mine, say(5)); assert.equal(a.ask, null); assert.equal(FM_LIVE.at(a, say(6)).ask, 8);
});
test('two phones: a broken message changes nothing', () => {
  const s = FM_LIVE.start(false), good = fmEvent(FM_LIVE.start(true), { ...FM_LIVE.start(true), auth: false })!; assert.equal(good.length, 33); assert.equal(fmApply(s, good).auth, true);
  for (const bad of [[], good.slice(1), good.map((v, i) => (i === 6 ? 12 : v)), good.map((v, i) => (i === 14 ? NaN : v)), good.map((v, i) => (i === 13 ? 5000 : v)), good.map((v, i) => (i === 3 ? -1e6 : v)), good.map((v, i) => (i === 9 ? 1e6 : v)), good.map((v, i) => (i === 11 ? 1e5 : v))]) assert.equal(fmApply(s, bad), s);
  assert.equal(FM_LIVE.at(s, [1, 2]), s);
});
test('screen: its own switch, exactly true; the shoot-out stays; no level to pick', () => {
  const s = readFileSync(new URL('../src/screens/games16/FootballMatch.tsx', import.meta.url), 'utf8'); assert.match(s, /game_footballmatch === true/); assert.ok(!/[Dd]ifficulty|Level \d|Easy|Medium/.test(s));
  const hub = (readFileSync(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')); assert.match(hub, /footballmatch: 'GameFootballMatch'/); assert.match(hub, /football: 'GameFootball'/);
});

test('two phones: the time comes from the phone that decides, however long the other one waited', () => {
  const a = fmNew('1-2-1', 'balanced', 'live', 7, 0, '1-2-1'), waited = { ...fmNew('1-2-1', 'balanced', 'live', 7, 1, '1-2-1'), auth: false, clock: 80 };
  const ev = fmEvent({ ...a, clock: 20 }, { ...a, clock: 20, auth: false, has: 9, last: 9 })!; assert.equal(fmApply(waited, ev).clock, 20);
  const late = fmEvent({ ...a, half: 3, clock: 700 }, { ...a, half: 3, clock: 700, auth: false, has: 9, last: 9 })!; assert.equal(fmApply(waited, late).half, 3);   // not refused
});

test('a competition: the phone draws what the server says, from its own end, and runs at once', () => {
  const pl = Array.from({ length: 10 }, (_, i) => [300 + i * 40, i < 5 ? 1200 : 300]).flat();
  const see = (t: number, more: Record<number, number> = {}) => { const v = [t, 1, 3, 4, 1, 0, 1, 20000, -1, 7, 7, 2, 7, 0, 0, 580, 300, 0, 0, ...pl, ...Array(10).fill(0), 0, 1, 0, 2]; for (const k in more) v[+k] = more[k]; return v; };
  const s = fmNew('2-2', 'press', 'live'), a = fmSee(s, see(5000), 0), b = fmSee(s, see(5000), 1);
  assert.deepEqual([a.score, a.has, a.me, b.score, b.has, b.me], [[1, 0], 7, 2, [0, 1], 2, 2]); assert.ok(Math.abs(b.ball.x - 0.42) < 1e-9 && Math.abs(b.ball.y - 1.2) < 1e-9); assert.deepEqual([b.form[0], b.form[1]], ['2-2', '1-2-1']);
  assert.equal(fmSee(a, see(4000), 0), a); assert.equal(fmSee(a, see(1000), 0).heard, 1000); assert.equal(fmSee(a, [1, 2], 0), a); assert.equal(fmSee(a, 'x', 0), a);
  let g = a; for (let i = 0; i < 6; i++) g = fmGlide(g, 1 / 60, 1, 0); assert.ok(g.pl[2].x > a.pl[2].x + 0.01 && Math.abs(g.pl[3].x - a.pl[3].x) < 1e-9);
  assert.equal(fmSee(a, see(6000, { 4: 2 }), 0).msg, 'GOAL!'); assert.equal(fmSee(a, see(6000, { 8: 1 }), 1).winner, 0);
  assert.deepEqual(fmSteer(a, 9, 3, 4, 'tackle'), [9, 600, 800, 3, 1, 1]);
});
test('a competition: the server plays by the same numbers', () => {
  const py = readFileSync(new URL('../../backend/app/game_rules/football_ref.py', import.meta.url), 'utf8'), read = (names: string) => { const m = py.match(new RegExp(`^${names} = ([^#\\n]+)`, 'm'))!; return m[1].replace(/[()\s]/g, '').split(',').map(Number); };
  assert.deepEqual(read('L, GOAL, HALF, EXTRA, LAST, TOUCH, SAVE').filter((_, i) => i !== 5), [L, ...GOAL, HALF, EXTRA, TOUCH, SAVE]);
  assert.deepEqual(read('RUN, DRIBBLE, KEEPER, PASS, SHOT, BOX, REACT, SAFE'), [RUN, DRIBBLE, KEEPER, PASS, SHOT, BOX, REACT, SAFE]);
  for (const [f, at] of Object.entries(FORMS)) assert.ok(py.replace(/\s/g, '').includes(`"${f}":(${at.map(p => `(${p.map(n => String(n).replace(/^0/, '')).join()})`).join()})`), f);
});
