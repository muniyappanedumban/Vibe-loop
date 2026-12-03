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
  const run = (jumps: boolean) => { let mine = 0, theirs = 0; for (let seed = 1; seed <= 12; seed++) {
    let s = vbNew(seed); for (let k = 0; k < 60 * 3600 && s.winner == null; k++) {
      const b = s.ball, p = ballAt(s); if (!b) { if (s.server === 0) s = play(s, 'serve', 0.5); s = step(s, 1 / 60); continue; }
      const wall = jumps && b.side === 1 && b.kind === 'set', run = jumps && b.side === 0 && b.by === 0 && s.touches === 1, dt = s.t - b.t0;
      if (canTouch(s, 0) && !(run && high(s, 0))) s = play(s, s.touches >= 2 ? (p!.z > 1 && s.pl[0].y <= 0.66 ? 'spike' : 'tip') : 'bump', s.pl[2].x + s.pl[3].x > 1 ? 0.12 : 0.88);
      else if ((wall && dt > b.T * 0.6) || (run && dt > 0.5 && s.pl[0].y < 0.66)) s = jump(s);
      const ty = wall ? 0.55 : run ? 0.62 : b.side === 0 ? Math.max(NET_Y + 0.05, b.ty) : 0.75; const go = (d: number) => (Math.abs(d) > 0.01 ? Math.sign(d) : 0);
      s = step(s, 1 / 60, go(b.tx - s.pl[0].x), go(ty - s.pl[0].y));
    } assert.notEqual(s.winner, null); mine += s.score[0]; theirs += s.score[1]; } return [mine, theirs]; };
  const a = run(false), b = run(true); console.log('volleyball points, on the ground / jumping', a, b); assert.ok(b[0] > a[0] + 20 && b[1] > 20);
});
