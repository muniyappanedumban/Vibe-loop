// R77 Badminton rules + flight (vibeloop6).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { badNew, hit, step, shuttle, reach, simulate, NET_Y, POINTS, CAP, type Bad } from '../src/lib/games16/badminton.ts';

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
