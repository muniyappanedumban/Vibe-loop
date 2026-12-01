// R77 Volleyball rules + flight (vibeloop6).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { vbNew, play, step, ballAt, canTouch, simulate, NET_Y, POINTS, type VB } from '../src/lib/games16/volleyball.ts';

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
