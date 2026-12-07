// R77 Badminton rules + flight (vibeloop6).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { badDoubles, myServe, openX, badNew, hit, step, shuttle, reach, simulate, NET_Y, POINTS, CAP, type Bad } from '../src/lib/games16/badminton.ts';

test('serve flies over the net into the far court and lands; the shuttle has a real arc', () => {
  let s = hit(badNew(), 'clear', 0.5); assert.ok(s.sh); const zs: number[] = [];
  for (let i = 0; i < 40; i++) { s = step(s, 1 / 60); const p = shuttle(s); if (p) zs.push(p.z); }
  assert.ok(Math.max(...zs) > 1.5, 'a clear goes high'); assert.ok(s.sh!.ty < NET_Y, 'lands on the far side');
});

test('you can only hit when the shuttle is in reach on your side; a smash needs height', () => {
  let s = badNew(); s = { ...s, server: 1 }; s = step(s, 1 / 60);                  // computer serves
  assert.ok(s.sh && s.sh.by === 1);
  const far = { ...s, me: { x: 0.05, y: 0.95 } };
  assert.equal(hit(far, 'drive').sh, far.sh, 'out of reach: nothing happens');
  assert.match(hit(far, 'drive').msg, /Too far/);
});

test('scoring: 21 wins by 2, deuce goes on, 30 caps it', () => {
  const at = (a: number, b: number): Bad => ({ ...badNew(), score: [a, b] as [number, number] });
  const land = (s: Bad, by: 0 | 1) => { let t = { ...s, sh: { x0: 0.5, y0: by ? 0.2 : 0.8, tx: 0.5, ty: by ? 0.8 : 0.2, t0: 0, T: 0.01, h: 0.9, by, kind: 'drive' as const, z0: 1, cleared: true } as any, t: 0 }; return step(t, 0.02); };
  assert.equal(land(at(20, 15), 0).winner, 0);
  assert.equal(land(at(20, 20), 0).winner, null);
  assert.equal(land(at(29, 29), 1).winner, 1);
  assert.equal(POINTS, 21); assert.equal(CAP, 30);
});

test('the computer is hard: a player who never moves loses 0–21, and a match always ends', () => {
  const lazy = simulate(() => ({ move: 0, fwd: 0, shot: null, aim: 0.5 }), 3, 600);
  assert.equal(lazy.winner, 1); assert.equal(lazy.score[0], 0);
});

test('a perfect tracker that always returns wins some points but the match still ends inside the cap', () => {
  const pro = simulate(s => {
    const p = shuttle(s); if (!p || !s.sh || s.sh.by === 0) { if (!s.sh && s.server === 0) return { move: 0, fwd: 0, shot: 'clear', aim: 0.1 }; return { move: 0, fwd: 0, shot: null, aim: 0.5 }; }
    const tx = s.sh.tx, ty = Math.max(NET_Y + 0.07, s.sh.ty);
    const move = Math.sign(tx - s.me.x) * (Math.abs(tx - s.me.x) > 0.01 ? 1 : 0), fwd = Math.sign(ty - s.me.y) * (Math.abs(ty - s.me.y) > 0.01 ? 1 : 0);
    return { move, fwd, shot: reach(s, 0) ? (p.z > 1.3 ? 'smash' : 'clear') : null, aim: s.cpu.x < 0.5 ? 0.93 : 0.07 };
  }, 5, 3600);
  assert.notEqual(pro.winner, null); assert.ok(Math.max(...pro.score) <= CAP);
});

// ---- doubles
const tracker = (s: Bad) => {
  if (!s.sh) return { move: 0, fwd: 0, shot: myServe(s) ? 'drop' as const : null, aim: 0.5 };
  if (s.sh.by === 0 || s.sh.to !== 0) return { move: 0, fwd: 0, shot: null, aim: 0.5 };
  const go = (d: number) => (Math.abs(d) > 0.01 ? Math.sign(d) : 0); const p = shuttle(s)!;
  return { move: go(s.sh.tx - s.me.x), fwd: go(Math.max(NET_Y + 0.07, s.sh.ty) - s.me.y), shot: reach(s, 0) ? (p.z > 1.3 ? 'smash' as const : 'clear' as const) : null, aim: openX(s, 0) };
};
/** The point goes to `to`: their opponents' shuttle lands out. */
const give = (s: Bad, to: 0 | 1) => step({ ...s, sh: { x0: 0.5, y0: 0.3, tx: 2, ty: to ? 0.2 : 0.8, t0: s.t, T: 0.01, h: 1, z0: 1, by: (1 - to) as 0 | 1, kind: 'drive', cleared: true } }, 0.02);

test('doubles: the serve order and courts follow the real rules', () => {
  let s = badDoubles(); assert.equal(s.pair!.srv, 0); assert.ok(s.me.x > 0.5, 'you start in the right-hand court');
  s = give(s, 0); assert.equal(s.pair!.srv, 0, 'the winner keeps serving'); assert.ok(s.me.x < 0.5, 'from the other court');
  s = give(s, 1); assert.deepEqual([s.server, s.pair!.srv], [1, 3], 'on 1 the left-hand player serves'); assert.ok(s.me.x < 0.5, 'a side that lost its serve stays put');
  s = give(s, 0); assert.deepEqual([s.score, s.pair!.srv], [[2, 1], 1], 'on 2 the right-hand player serves: your partner'); assert.equal(myServe(s), false);
  assert.equal(hit(s, 'drop').sh, null, 'you cannot serve for your partner');
});

test('doubles: a serve goes to the diagonal court and only that player may return it', () => {
  for (const aim of [0, 0.5, 1]) for (const k of ['drop', 'clear'] as const) {
    const s = hit(badDoubles(), k, aim); assert.equal(s.sh!.to, 2); assert.ok(s.sh!.tx > 0 && s.sh!.tx < 0.5 && s.sh!.ty >= 0.06 && s.sh!.ty < 0.35);
  }
  let s: Bad = { ...give(badDoubles(), 1) }; while (!s.sh) s = step(s, 1 / 60);
  assert.equal(s.sh!.by, 1); const to = s.sh!.to!, t = { ...s, t: s.sh!.t0 + s.sh!.T * 0.9 }; const p = shuttle(t)!;
  assert.equal(reach({ ...t, me: { x: p.x, y: p.y } }, 0), to === 0);
});

test('doubles: matches end, effort pays, and old states are not changed', () => {
  const s0 = badDoubles(); const before = JSON.stringify(s0); step(hit(s0, 'drop'), 0.1); assert.equal(JSON.stringify(s0), before);
  let mine = 0, lazy = 0;
  for (let seed = 1; seed <= 6; seed++) {
    const a = simulate(tracker, seed, 7200, badDoubles(seed)), b = simulate(() => ({ move: 0, fwd: 0, shot: null, aim: 0.5 }), seed, 7200, badDoubles(seed));
    assert.notEqual(a.winner, null); assert.notEqual(b.winner, null); mine += a.score[0] - a.score[1]; lazy += b.score[0] - b.score[1];
  }
  console.log('doubles margins', mine, lazy); assert.ok(mine > lazy);
});

// ---- doubles between four phones
import { BAD_LIVE4 } from '../src/lib/games16/badminton.ts';
/** Four phones playing a match, each with useGameLink's rule: an event is sent again until a newer one is heard. `lose` drops that share of the messages. */
function fourPhones(lose: number, until = 3600) {
  let r = 11; const rnd = () => (r = (r * 1103515245 + 12345) % 2147483648) / 2147483648; const L = BAD_LIVE4;
  const ph = [0, 1, 2, 3].map(seat => ({ s: L.start(seat === 0, seat), n: 0, held: null as null | { n: number; v: number[] } })); let clash = 0; const late: [number, number, { n: number; v: number[] }][] = [];
  const say = (i: number, m: { n: number; v: number[] }, t: number) => { for (let j = 0; j < 4; j++) if (j !== i && rnd() >= lose) late.push([t + 0.03 + rnd() * 0.05, j, m]); };
  let t = 0; for (let k = 0; t < until && ph.some(p => p.s.winner == null); k++, t = k / 60) {
    for (let q = late.length - 1; q >= 0; q--) if (late[q][0] <= t) { const [, j, m] = late.splice(q, 1)[0], p = ph[j]; if (m.n === p.n && p.held && m.v.join() !== p.held.v.join()) clash++; if (m.n > p.n) { p.n = m.n; p.held = null; p.s = L.apply(p.s, m.v); } }
    ph.forEach((p, i) => {
      const a = tracker(p.s), miss = !!p.s.sh && Math.sin((p.n + 1) * 91.7 + i * 47.3) > 0.5; let was = p.s; const did = (n: Bad) => { const v = L.event(was, n); p.s = was = n; if (v) { p.held = { n: ++p.n, v }; say(i, p.held, t); } };
      if (p.s.winner != null) { if (k % 60 === 0 && p.held) say(i, p.held, t); return; }
      if (a.shot && !miss) did(hit(p.s, a.shot, a.aim)); did(step(p.s, 1 / 60, a.move, a.fwd));
      if (k % 12 === i) { const at = L.stand(p.s); ph.forEach((o, j) => { if (j !== i) o.s = L.at(o.s, at); }); }
      if (k % 60 === 0 && p.held) say(i, p.held, t);
    });
  }
  return { ph, clash, t };
}
test('four phones: a whole match agrees on the score, the server and the winner, also when messages are lost', () => {
  for (const lose of [0, 0.3]) {
    const { ph, clash, t } = fourPhones(lose); const s = ph.map(p => p.s); console.log('four phones', lose, s[0].score, Math.round(t) + ' s');
    assert.equal(clash, 0, 'two phones never speak at once'); assert.deepEqual(s.map(x => x.winner != null), [true, true, true, true]);
    assert.deepEqual(s[1].score, s[0].score); for (const i of [2, 3]) assert.deepEqual([...s[i].score].reverse(), s[0].score);
    assert.equal(s[0].winner, s[1].winner); assert.equal(s[2].winner, s[3].winner); assert.notEqual(s[0].winner, s[2].winner);
    assert.ok(Math.max(...s[0].score) >= POINTS && Math.min(...s[0].score) > 2, 'both sides win points and serve');
  }
});
test('four phones: one serves, the court is the same for everybody, and bad messages change nothing', () => {
  const L = BAD_LIVE4, s = [0, 1, 2, 3].map(i => L.start(i === 0, i)); assert.deepEqual(s.map(myServe), [true, false, false, false]);
  assert.ok(s[0].me.x === s[1].pair!.a.x && Math.abs(s[2].cpu.x - (1 - s[0].me.x)) < 1e-9, 'the same place, seen from the other side');
  const b = hit(s[0], 'drop', 0.5), v = L.event(s[0], b)!; const on = [1, 2, 3].map(i => L.apply(s[i], v)); assert.deepEqual(on.map(x => x.sh!.to), [2, 0, 1]); assert.deepEqual(on.map(x => x.sh!.by), [0, 1, 1]);
  assert.ok(v.every(Number.isInteger) && v.length <= 64 && JSON.stringify({ seq: 9, n: 999, v }).length < 400);
  for (const bad of [[], [1], v.map((x, i) => (i === 7 ? 1 : x)), v.map((x, i) => (i === 10 ? 9 : x)), v.map(() => NaN)]) assert.equal(L.apply(s[2], bad), s[2]);
  assert.equal(L.at(s[1], [9, 1, 1]), s[1]);
});

// ---- a competition: the server's referee (backend/app/game_rules/badminton_ref.py) reads what two honest phones send. badminton_rallies.json is
// what this test plays, and the server's test judges the same file; run with WRITE=1 after a rules change.
import { BAD_LIVE } from '../src/lib/games16/badminton.ts';
import { readFileSync, writeFileSync } from 'node:fs';
test('a whole match between two phones is the one the referee is tested with', () => {
  const L = BAD_LIVE, ph = [0, 1].map(i => ({ s: L.start(i === 0), n: 0 })); const out: [number, number, number[]][] = []; const late: [number, number, number, number[]][] = []; let r = 5; const rnd = () => (r = (r * 1103515245 + 12345) % 2147483648) / 2147483648;
  for (let k = 0, t = 0; k < 60 * 3600 && ph.some(p => p.s.winner == null); k++, t = k / 60) {
    for (let q = late.length - 1; q >= 0; q--) if (late[q][0] <= t) { const [, j, n, v] = late.splice(q, 1)[0]; ph[j].n = n; ph[j].s = L.apply(ph[j].s, v); }
    ph.forEach((p, i) => { const s = p.s; if (s.winner != null) return; const f = s.sh, b = shuttle(s); const go = (d: number) => (Math.abs(d) > 0.012 ? Math.sign(d) : 0); const mine = f && f.by === 1;
      const shot = !f ? (myServe(s) && s.t - (s.idleFrom ?? 0) > 0.5 ? 'clear' as const : null) : mine && reach(s, 0) && Math.sin(p.n * 37.1 + i) < 0.85 ? (b!.z > 1.3 && rnd() < 0.4 ? 'smash' as const : (['clear', 'drop', 'drive'] as const)[Math.floor(rnd() * 3)]) : null;
      const did = (a: Bad, c: Bad) => { p.s = c; const v = L.event(a, c); if (v) { p.n++; out.push([Math.round(t * 1000) + 40, i, v]); late.push([t + 0.08, 1 - i, p.n, v]); } };
      if (shot) did(s, hit(s, shot, s.cpu.x < 0.5 ? 0.9 : 0.1)); const now = p.s; did(now, step(now, 1 / 60, mine ? go(f!.tx - s.me.x) : go(0.5 - s.me.x), mine ? go(Math.max(0.57, f!.ty) - s.me.y) : go(0.78 - s.me.y))); });
  }
  const file = new URL('../../backend/tests/badminton_rallies.json', import.meta.url); if (process.env.WRITE) writeFileSync(file, JSON.stringify(out) + '\n');
  assert.deepEqual(JSON.parse(readFileSync(file, 'utf8')), out); assert.notEqual(ph[0].s.winner, null); assert.notEqual(ph[0].s.winner, ph[1].s.winner); assert.ok(Math.min(...ph[0].s.score) > 2); console.log('referee match', ph[0].s.score, out.length, 'events');
});
test('a refused shot costs the rally', () => { const s = hit(BAD_LIVE.start(true), 'clear', 0.5), n = BAD_LIVE.lose(s); assert.deepEqual([n.score, n.sh, n.server], [[0, 1], null, 1]); assert.equal(BAD_LIVE.event(s, n)!.length, 4); });
test('a silent opponent: the rally can be claimed after a while, and their phone hears it', () => {
  const L = BAD_LIVE, s = hit(L.start(true), 'clear', 0.5); assert.equal(L.claim(s), null); assert.equal(L.claim({ ...s, t: 5 }), null); const c = L.claim({ ...s, t: 10 })!; assert.deepEqual([c.g.score, c.v], [[1, 0], [1, 0, 0, -1, 1]]);
  const o = L.apply(L.start(false), c.v); assert.deepEqual([o.score, o.server], [[0, 1], 1]); assert.match(o.msg, /too long/); assert.equal(L.claim({ ...L.start(false), t: 10 }), null); assert.deepEqual(L.claim({ ...L.start(false), t: 17 })!.g.score, [1, 0]);
});
