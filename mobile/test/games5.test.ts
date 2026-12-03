// R51 batch 1 rules: Dots & Boxes, Snakes & Ladders, Reaction Race, Colour Sequence, Maze Escape.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { dbNew, dbPlay, dbValid, dbOver, dbScores } from '../src/lib/games5/dotsBoxes.ts';
import { slNew, slMove, JUMPS } from '../src/lib/games5/snakeLadder.ts';
import { rrNew, rrStart, rrTap, rrDone, rrAverage } from '../src/lib/games5/reaction.ts';
import { csNew, csPress } from '../src/lib/games5/colorSequence.ts';
import { mzNew, mzMove, mzOut } from '../src/lib/games5/maze.ts';
test('dots & boxes: closing a box scores and plays again; bad or repeated lines are refused', () => {
  let s = dbNew(1); for (const k of ['h 0 0', 'h 1 0', 'v 0 0']) s = dbPlay(s, k);
  assert.equal(s.turn, 1); s = dbPlay(s, 'v 0 1'); assert.deepEqual(dbScores(s), [0, 1]); assert.equal(s.turn, 1); assert.equal(dbOver(s), true);
  assert.equal(dbValid(dbNew(2), 'h 3 0'), false); assert.equal(dbValid(dbNew(2), 'x 0 0'), false); const t = dbPlay(dbNew(2), 'h 0 0'); assert.equal(dbPlay(t, 'h 0 0'), t);
});
test('snakes & ladders: ladders, snakes, exact 100, a six plays again, overshoot stays', () => {
  let s = slMove(slNew(2), 4); assert.equal(s.pos[0], 25); assert.equal(s.turn, 1);
  s = { pos: [97, 0], turn: 0, winner: null }; assert.equal(slMove(s, 5).pos[0], 97); assert.equal(slMove(s, 3).winner, 0);
  assert.equal(slMove(slNew(2), 6).turn, 0); assert.equal(slMove(slNew(2), 7).pos[0], 0); for (const [a, b] of Object.entries(JUMPS)) assert.ok(+a !== b && b >= 1 && b < 100);
});
test('reaction race: early tap is a miss; average of the rest; 5 rounds', () => {
  let s = rrNew(); for (const [start, tap] of [[0, 500], [0, 2000], [0, 1300], [0, 1250], [0, 1200]]) { s = rrStart(s, start, 1000); s = rrTap(s, tap); }
  assert.deepEqual(s.times, [null, 1000, 300, 250, 200]); assert.equal(rrDone(s), true); assert.equal(rrAverage(s), 438); assert.equal(rrTap(s, 9999), s);
});
test('colour sequence: grows on a full right answer, ends on a wrong press, same seed same pattern', () => {
  let s = csNew(7); assert.deepEqual(csNew(7).seq, s.seq); s = csPress(s, s.seq[0], 7); assert.equal(s.seq.length, 2); assert.equal(s.best, 1);
  const wrong = (s.seq[0] + 1) % 4; assert.equal(csPress(s, wrong, 7).over, true);
});
test('maze: perfect maze reaches the exit; walls block', () => {
  const m = mzNew(5, 5, 3); assert.equal(mzMove(m, 'up'), m); assert.equal(mzMove(m, 'left'), m);
  // breadth-first from the start reaches the last cell through open walls only
  const seen = new Set([0]); const q = [0]; while (q.length) { const i = q.shift()!; const x = i % 5, y = Math.floor(i / 5); const w = m.walls[i];
    for (const [ok, j] of [[!w[0], i - 5], [!w[1], i + 1], [!w[2], i + 5], [!w[3], i - 1]] as [boolean, number][]) if (ok && !seen.has(j)) { seen.add(j); q.push(j); } void x; void y; }
  assert.equal(seen.size, 25); assert.equal(mzOut({ ...m, at: 24 }), true);
});
