// R77 Volleyball rules + flight (vibeloop6).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { vbNew, play, step, ballAt, canTouch, simulate, NET_Y, POINTS, type VB, type Shot } from '../src/lib/games16/volleyball.ts';

test('serve goes over the net and the rally plays itself out; a point is scored', () => {
  let s = play(vbNew(), 'serve', 0.5); assert.ok(s.ball && s.ball.side === 1);
  for (let i = 0; i < 60 * 20 && s.score[0] + s.score[1] === 0; i++) s = step(s, 1 / 60);
  assert.equal(s.score[0] + s.score[1], 1);
});

test('three touches max: a fourth keep-it-up shot is refused; spike needs a high ball at the net', () => {
  const s: VB = { ...vbNew(), ball: { x0: 0.3, y0: 0.6, tx: 0.3, ty: 0.7, t0: 0, T: 1, h: 2, z0: 1, side: 0, by: 1, kind: 'bump' }, touches: 2, t: 0.5 };
  s.pl[0] = { x: 0.3, y: 0.65 };
  assert.ok(canTouch(s, 0));
  assert.match(play(s, 'bump').msg, /Third touch/);
  const low: VB = { ...s, touches: 0, ball: { ...s.ball!, h: 0.4, z0: 0.3 }, pl: s.pl.map(p => ({ ...p })) as VB['pl'] }; low.pl[0] = { x: 0.3, y: 0.65 };
  assert.match(play(low, 'spike').msg, /Spike needs/);
});

test('rally scoring to 15, two clear', () => {
  const at = (a: number, b: number): VB => ({ ...vbNew(), score: [a, b] as [number, number], t: 0,
    ball: { x0: 0.5, y0: 0.3, tx: 0.5, ty: 0.8, t0: 0, T: 0.01, h: 1, z0: 1, side: 0, by: 2, kind: 'spike', over: true } as any });
  assert.equal(step(at(13, 14), 0.02).winner, 1);
  assert.equal(step(at(14, 14), 0.02).winner, null);
  assert.equal(POINTS, 15);
});

test('hardest computer team: a player who never touches the ball loses the match', () => {
  const s = simulate(() => ({ move: 0, fwd: 0, shot: null, aim: 0.5 }), 4, 900);
  assert.equal(s.winner, 1);
});

test('matches always end', () => {
  const s = simulate(st => { const p = ballAt(st); if (!st.ball) return { move: 0, fwd: 0, shot: st.server === 0 ? 'serve' : null, aim: 0.5 };
    const b = st.ball; const tx = b.tx, ty = Math.max(NET_Y + 0.05, b.ty);
    return { move: Math.sign(tx - st.pl[0].x), fwd: Math.sign(ty - st.pl[0].y), shot: canTouch(st, 0) ? (st.touches >= 2 ? (p && p.z > 1 ? 'spike' : 'tip') : 'set') : null, aim: st.pl[2].x < 0.5 ? 0.9 : 0.1 }; }, 9, 3600);
  assert.notEqual(s.winner, null);
});

// ---- jump and block
import { jump, high, VB_LIVE, JUMP_T } from '../src/lib/games16/volleyball.ts';
/** Their spike comes over the net at x = 0.5; I stand there. */
const attack = (kind: Shot = 'spike'): VB => ({ ...vbNew(), t: 1, readyAt: 99, pl: [{ x: 0.5, y: 0.56 }, { x: 0.9, y: 0.9 }, { x: 0.5, y: 0.42 }, { x: 0.8, y: 0.2 }],
  ball: { x0: 0.5, y0: 0.42, tx: 0.5, ty: 0.9, t0: 1.3, T: 0.42, h: 0.4, z0: 1.8, side: 0, by: 2, kind } });
const over = (s: VB) => { for (let i = 0; i < 60 && s.ball && !s.ball.over && s.ball.kind !== 'block'; i++) s = step(s, 1 / 60); return s; };
test('a jump at the net in time blocks their spike; standing, jumping elsewhere or a serve does not', () => {
  const b = over(jump(attack())); assert.equal(b.ball!.kind, 'block'); assert.deepEqual([b.ball!.side, b.ball!.by, b.touches], [1, 0, 0]); assert.ok(b.ball!.ty < NET_Y);
  let s = b; for (let i = 0; i < 90 && !s.score[0]; i++) s = step({ ...s, readyAt: 99 }, 1 / 60); assert.deepEqual(s.score, [1, 0], 'nobody reaches it: our point');
  assert.notEqual(over(attack()).ball!.kind, 'block'); const far = attack(); far.pl[0].x = 0.7; assert.notEqual(over(jump(far)).ball!.kind, 'block'); const deep = attack(); deep.pl[0].y = 0.8; assert.notEqual(over(jump(deep)).ball!.kind, 'block');
  assert.notEqual(over(jump(attack('serve'))).ball!.kind, 'block');
});
test('in the air you cannot move or jump again, and you come down', () => {
  const a = step(jump(attack()), 0.2, 1, 0); assert.equal(a.pl[0].x, 0.5); assert.ok(high(a, 0) > 0.5); assert.equal(jump(a), a); assert.equal(high(step(a, JUMP_T), 0), 0); assert.equal(jump(vbNew()).jump[0], -9, 'not before a serve');
});
test('a spike from a jump is faster, and the computer blocks at the net too', () => {
  const s: VB = { ...vbNew(), t: 1, ball: { x0: 0.5, y0: 0.6, tx: 0.5, ty: 0.56, t0: 0.35, T: 0.9, h: 2.2, z0: 1, side: 0, by: 1, kind: 'set' }, touches: 2 }; s.pl[0] = { x: 0.5, y: 0.57 };
  const ground = play(s, 'spike', 0.5), air = play({ ...s, jump: [0.8, -9, -9, -9] }, 'spike', 0.5); assert.ok(air.ball!.T < ground.ball!.T);
  const up: VB = { ...s, jump: [-9, -9, 0.7, -9], pl: [s.pl[0], s.pl[1], { x: 0.5, y: 0.44 }, s.pl[3]] }; assert.equal(over(play(up, 'spike', 0.5)).ball!.by, 2);
});
test('two phones: the block is made on the phone of whoever blocks, and the other phone sees it', () => {
  const L = VB_LIVE, me = { ...L.start(true), t: 5 }; const them: VB = { ...L.start(false), t: 2, pl: [{ x: 0.5, y: 0.56 }, { x: 0.9, y: 0.9 }, { x: 0.5, y: 0.44 }, { x: 0.8, y: 0.2 }] };
  const mine: VB = { ...me, pl: [{ x: 0.5, y: 0.57 }, me.pl[1], { x: 0.5, y: 0.44 }, me.pl[3]], touches: 2, ball: { x0: 0.5, y0: 0.6, tx: 0.5, ty: 0.56, t0: 4.35, T: 0.9, h: 2.2, z0: 1, side: 0, by: 1, kind: 'set' } };
  const hit = play(mine, 'spike', 0.5), ev = L.event(mine, hit)!; let t = L.apply({ ...them, jump: [1.7, -9, -9, -9] }, ev); const before = t; t = over(t); assert.equal(t.ball!.kind, 'block');
  const back = L.apply(over(hit), L.event(before, t)!); assert.deepEqual([back.ball!.kind, back.ball!.by, back.ball!.side, back.touches], ['block', 2, 0, 0]);
  assert.ok(high(L.at(me, L.stand({ ...them, jump: [1.7, -9, -9, -9] })), 2) > 0.5, 'their jump is seen'); assert.equal(high(L.at(me, L.stand(them)), 2), 0);
});
test('jumping decides matches: the same player scores far more with jump spikes and blocks, and the computer still scores', () => {
  const run = (jumps: boolean, ease = 0) => { let mine = 0, theirs = 0; for (let seed = 1; seed <= 12; seed++) {
    let s: VB = { ...vbNew(seed), ease }; for (let k = 0; k < 60 * 3600 && s.winner == null; k++) {
      const b = s.ball, p = ballAt(s); if (!b) { if (s.server === 0) s = play(s, 'serve', 0.5); s = step(s, 1 / 60); continue; }
      const wall = jumps && b.side === 1 && b.kind === 'set', run = jumps && b.side === 0 && b.by === 0 && s.touches === 1, dt = s.t - b.t0;
      if (canTouch(s, 0) && !(run && high(s, 0))) s = play(s, s.touches >= 2 ? (p!.z > 1 && s.pl[0].y <= 0.66 ? 'spike' : 'tip') : 'bump', s.pl[2].x + s.pl[3].x > 1 ? 0.12 : 0.88);
      else if ((wall && dt > b.T * 0.6) || (run && dt > 0.5 && s.pl[0].y < 0.66)) s = jump(s);
      const ty = wall ? 0.55 : run ? 0.62 : b.side === 0 ? Math.max(NET_Y + 0.05, b.ty) : 0.75; const go = (d: number) => (Math.abs(d) > 0.01 ? Math.sign(d) : 0);
      s = step(s, 1 / 60, go(b.tx - s.pl[0].x), go(ty - s.pl[0].y));
    } assert.notEqual(s.winner, null); mine += s.score[0]; theirs += s.score[1]; } return [mine, theirs]; };
  const a = run(false), b = run(true); console.log('volleyball points, on the ground / jumping', a, b); assert.ok(b[0] > a[0] + 20 && b[1] > 20); const c = run(true, 4); console.log('volleyball points, made easier by staff', c); assert.ok(c[0] - c[1] > b[0] - b[1] + 20);
});

// ---- four phones
import { VB_LIVE4 } from '../src/lib/games16/volleyball.ts';
function fourPhones(lose: number) {
  let r = 11; const rnd = () => (r = (r * 1103515245 + 12345) % 2147483648) / 2147483648; const L = VB_LIVE4; let clash = 0, blocks = 0, spikes = 0; const served = new Set<number>();
  const ph = [0, 1, 2, 3].map(seat => ({ s: L.start(seat === 0, seat), n: 0, held: null as null | { n: number; v: number[] } })); const late: [number, number, { n: number; v: number[] }][] = [];
  const say = (i: number, m: { n: number; v: number[] }, t: number) => { for (let j = 0; j < 4; j++) if (j !== i && rnd() >= lose) late.push([t + 0.03 + rnd() * 0.05, j, m]); };
  let t = 0; for (let k = 0; t < 3600 && ph.some(p => p.s.winner == null); k++, t = k / 60) {
    for (let q = late.length - 1; q >= 0; q--) if (late[q][0] <= t) { const [, j, m] = late.splice(q, 1)[0], p = ph[j]; if (m.n === p.n && p.held && m.v.join() !== p.held.v.join()) clash++; if (m.n > p.n) { p.n = m.n; p.held = null; p.s = L.apply(p.s, m.v); } }
    ph.forEach((p, i) => { let was = p.s; if (k % 60 === 0 && p.held) say(i, p.held, t); if (was.winner != null) return;
      const did = (n: VB) => { const v = L.event(was, n); p.s = was = n; if (v) { if (v[7] === 5) blocks++; if (v[7] === 3) spikes++; if (v[7] === 0) served.add(v[8]); p.held = { n: ++p.n, v }; say(i, p.held, t); } };
      const b = was.ball, q = ballAt(was), go = (d: number) => (Math.abs(d) > 0.012 ? Math.sign(d) : 0); const mine = b && b.side === 0 && b.to === 0, wall = b && b.side === 1 && b.kind === 'set' && Math.abs(was.pl[0].x - b.tx) <= Math.abs(was.pl[1].x - b.tx);
      if (!b) { if (was.server === 0 && was.four!.srv === 0 && was.t - was.idleFrom > 0.4) did(play(was, 'serve', 0.5)); }
      else if (mine && canTouch(was, 0) && Math.sin(p.n * 91.7 + i * 5) < 0.75) did(play(was, was.touches >= 2 ? (q!.z > 1 && was.pl[0].y <= 0.66 ? 'spike' : 'tip') : was.touches ? 'set' : 'bump', was.pl[2].x + was.pl[3].x > 1 ? 0.12 : 0.88));
      else if (wall && Math.sin(p.n * 53.1 + i) > 0.3 && was.t - b.t0 > b.T * 0.55) did(jump(was));
      const tx = mine || wall ? b.tx : 0.3 + (i % 2) * 0.4, ty = mine ? Math.max(NET_Y + 0.05, b.ty) : wall ? 0.55 : 0.76; did(step(was, 1 / 60, go(tx - was.pl[0].x), go(ty - was.pl[0].y)));
      if (k % 12 === i) { const at = L.stand(p.s); ph.forEach((o, j) => { if (j !== i) o.s = L.at(o.s, at); }); } });
  }
  return { s: ph.map(p => p.s), clash, blocks, spikes, served, t };
}
test('four phones: whole matches agree on score, server and winner, also when messages are lost; blocks and all four serves happen', () => {
  let blocks = 0; for (const lose of [0, 0.3]) {
    const { s, clash, blocks: b, spikes, served, t } = fourPhones(lose); blocks += b; console.log('volleyball, four phones', lose, s[0].score, Math.round(t) + ' s', 'spikes', spikes, 'blocks', b);
    assert.equal(clash, 0, 'two phones never speak at once'); assert.ok(s.every(x => x.winner != null)); assert.deepEqual(s[1].score, s[0].score); for (const i of [2, 3]) assert.deepEqual([...s[i].score].reverse(), s[0].score);
    assert.equal(s[0].winner, s[1].winner); assert.equal(s[2].winner, s[3].winner); assert.notEqual(s[0].winner, s[2].winner); assert.ok(Math.min(...s[0].score) > 2 && spikes > 3); assert.equal(served.size, 4);
  } assert.ok(blocks > 0);
});
test('four phones: one ball for everybody, only one player may take it, and bad messages change nothing', () => {
  const L = VB_LIVE4, s = [0, 1, 2, 3].map(i => L.start(i === 0, i)); assert.ok(Math.abs(s[0].pl[0].x - s[1].pl[1].x) < 1e-9 && Math.abs(s[2].pl[2].x - (1 - s[0].pl[0].x)) < 1e-9);
  const a = play(s[0], 'serve', 0.5), v = L.event(s[0], a)!, on = [1, 2, 3].map(i => L.apply(s[i], v)); assert.equal(on.filter(x => x.ball!.to === 0).length, 1); assert.equal(play(s[1], 'serve').ball, null, 'only the server serves');
  for (const bad of [[], [1], v.map((x, i) => (i === 7 ? 9 : x)), v.map((x, i) => (i === 9 ? 0 : x)), v.map(() => NaN)]) assert.equal(L.apply(s[2], bad), s[2]); assert.equal(L.at(s[1], [9, 1, 1, 1]), s[1]); assert.ok(v.length <= 64 && JSON.stringify({ n: 999, v }).length < 400);
});

// ---- a competition: the server's referee (backend/app/game_rules/volleyball_ref.py) reads what two honest phones send. volleyball_rallies.json is what
// this test plays, and the server's test judges the same file; run with WRITE=1 after a rules change.
import { readFileSync, writeFileSync } from 'node:fs';
test('a whole match between two phones is the one the referee is tested with', () => {
  const L = VB_LIVE, ph = [0, 1].map(i => ({ s: L.start(i === 0), n: 0 })), out: [number, number, number[]][] = [], late: [number, number, number, number[]][] = [], kinds = new Set<number>();
  for (let k = 0, t = 0; k < 60 * 3600 && ph.some(p => p.s.winner == null); k++, t = k / 60) {
    for (let q = late.length - 1; q >= 0; q--) if (late[q][0] <= t) { const [, j, n, v] = late.splice(q, 1)[0]; if (n > ph[j].n) { ph[j].n = n; ph[j].s = L.apply(ph[j].s, v); } }
    ph.forEach((p, i) => { if (p.s.winner != null) return; const go = (d: number) => (Math.abs(d) > 0.012 ? Math.sign(d) : 0);
      const did = (n: VB) => { const v = L.event(p.s, n); p.s = n; if (v) { p.n++; out.push([Math.round(t * 1000) + 40, i, v]); late.push([t + 0.08, 1 - i, p.n, v]); if (v.length > 5) kinds.add(v[5]); } };
      const s = p.s, b = s.ball, q = ballAt(s), ours = b?.side === 0, run = ours && b.by === 1 && s.touches === 2, wall = b?.side === 1 && b.kind === 'set';
      if (!b) { if (s.server === 0 && s.t - s.idleFrom > 0.5) did(play(s, 'serve', 0.5)); }
      else if (ours && canTouch(s, 0) && Math.sin(p.n * 37.1 + i * 6) < 0.8 && !(run && s.t - b.t0 < 0.6)) did(play(s, s.touches >= 2 ? (q!.z > 1 && s.pl[0].y <= 0.66 && Math.sin(p.n * 11.3) < 0.7 ? 'spike' : 'tip') : s.touches ? 'set' : 'bump', s.pl[2].x + s.pl[3].x > 1 ? 0.12 : 0.88));
      else if ((wall && Math.sin(p.n * 53.1 + i) > -0.3 && s.t - b.t0 > 0.45) || (run && s.t - b.t0 > 0.4 && s.pl[0].y < 0.66)) did(jump(s));
      const tx = ours || wall ? b!.tx : 0.3, ty = ours ? Math.max(NET_Y + 0.05, b!.ty) : wall ? 0.55 : 0.78; did(step(p.s, 1 / 60, go(tx - p.s.pl[0].x), go(ty - p.s.pl[0].y)));
      if (k % 12 === i) ph[1 - i].s = L.at(ph[1 - i].s, L.stand(p.s)); });
  }
  const file = new URL('../../backend/tests/volleyball_rallies.json', import.meta.url); if (process.env.WRITE) writeFileSync(file, JSON.stringify(out) + '\n');
  console.log('referee match', ph[0].s.score, out.length, 'events, kinds', [...kinds].sort().join()); assert.deepEqual(JSON.parse(readFileSync(file, 'utf8')), out);
  assert.notEqual(ph[0].s.winner, null); assert.notEqual(ph[0].s.winner, ph[1].s.winner); assert.deepEqual([...ph[1].s.score].reverse(), ph[0].s.score); assert.ok(Math.min(...ph[0].s.score) > 2 && kinds.size === 6);
});
test('a competition: a refused touch costs the rally, and silence costs it too', () => {
  const L = VB_LIVE, s = play(L.start(true), 'serve', 0.5), n = L.lose(s); assert.deepEqual([n.score, n.ball, n.server], [[0, 1], null, 1]); assert.equal(L.event(s, n)!.length, 4);
  assert.equal(L.claim(s), null); assert.equal(L.claim({ ...s, t: 5 }), null); const c = L.claim({ ...s, t: 10 })!; assert.deepEqual([c.g.score, c.v], [[1, 0], [1, 0, 0, -1, 1]]);
  const o = L.apply(L.start(false), c.v); assert.deepEqual([o.score, o.server], [[0, 1], 1]); assert.match(o.msg, /too long/);
  assert.equal(L.claim({ ...L.start(true), t: 60 }), null, 'my own serve'); assert.deepEqual(L.claim({ ...L.start(false), t: 17 })!.g.score, [1, 0]);
  assert.equal(L.claim({ ...s, t: 60, ball: { ...s.ball!, tx: 1.04 } }), null, 'my ball is out: I give it up'); assert.ok(L.claim({ ...s, t: 60, ball: { ...s.ball!, by: 2, side: 0, tx: 1.04 } }), 'theirs is out: they do');
});
