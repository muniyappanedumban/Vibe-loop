// The computer's side of Ludo and Carrom.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { ludoNew, ludoBest, ludoRoll, ludoMove, movable } from '../src/lib/games16/ludo.ts';
import { carromNew, carromBest, placeStriker, shoot, playOut, moving } from '../src/lib/games16/carrom.ts';
const seeded = (n: number) => () => ((n = (n * 1103515245 + 12345) % 2147483648) / 2147483648);
test('Ludo: it sends a piece back rather than only walking', () => {
  const s = ludoNew([0, 2]); s.turn = 1; s.pos[2] = [10, 20, -1, -1]; s.pos[0] = [(12 + 26) % 52, -1, -1, -1]; s.roll = 2;
  assert.equal(ludoBest(s), 0); assert.equal(ludoMove(s, 0).pos[0][0], -1); assert.equal(ludoBest({ ...s, roll: null }), null);
});
test('Ludo: it finishes games and beats somebody who moves any piece', () => {
  let wins = 0; const r = seeded(7);
  for (let g = 0; g < 100; g++) { let s = ludoNew([0, 2]); s.turn = g % 2; let n = 0;
    while (s.winner == null && n++ < 5000) { if (s.roll == null) s = ludoRoll(s, 1 + Math.floor(r() * 6)); else { const c = movable(s, s.roll); s = ludoMove(s, s.turn ? ludoBest(s)! : c[Math.floor(r() * c.length)]); } }
    assert.ok(s.winner != null); if (s.winner === 2) wins++; }
  assert.ok(wins >= 60, `${wins} of 100`);
});
test('Carrom: every shot is legal, from both sides, and a whole game ends', async () => {
  let s = carromNew(); let n = 0;
  while (s.winner == null && n++ < 150) { const b = (await carromBest(s))!; const p = placeStriker(s, b.x), shot = shoot(p, b.angle, b.power); assert.ok(moving(shot), `shot ${n}`); s = playOut(shot); }
  assert.ok(s.winner != null, `no winner after ${n} shots: ${s.score}`);
  assert.equal(await carromBest(carromNew(), async () => false), null, 'leaving the game stops the search');
});
