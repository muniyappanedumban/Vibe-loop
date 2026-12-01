// R51 batch 2 rules: Pallanguzhi, This or That, Emoji Mystery, Riddle Battle, Quick Quiz Duel.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { pzNew, pzMove, pzTotal, pzMine } from '../src/lib/games5/pallanguzhi.ts';
import { THIS_OR_THAT, EMOJI, RIDDLES, DUEL, isRight, duelPoints, norm } from '../src/lib/games5/content.ts';
test('pallanguzhi: seeds are never created or lost; only your own non-empty pit; turns pass; ends', () => {
  let s = pzNew(); assert.equal(pzTotal(s), 70); assert.equal(pzMove(s, 9), s);
  for (let k = 0; k < 400 && !s.over; k++) { const mine = [...Array(14).keys()].filter(i => pzMine(s, i) && s.pits[i] > 0); s = pzMove(s, mine[k % mine.length]); assert.equal(pzTotal(s), 70); }
  assert.equal(s.over, true);
});
test('content is our own, sizes sane, answers checked loosely in any script', () => {
  assert.ok(THIS_OR_THAT.length >= 10 && EMOJI.length >= 8 && RIDDLES.length >= 5 && DUEL.length === 10);
  for (const d of DUEL) assert.ok(d.ok >= 0 && d.ok < d.a.length);
  assert.equal(isRight('  Clock! ', 'clock'), true); assert.equal(isRight('aakash', 'आकाश', ['sky', 'aakash']), true); assert.equal(isRight('மனிதன்', 'மனிதன்'), true); assert.equal(isRight('', 'x'), false);
  assert.equal(norm('Deepa-vali'), 'deepavali');
});
test('quiz duel points: right 10 plus speed; wrong 0', () => { assert.equal(duelPoints(true, 0), 20); assert.equal(duelPoints(true, 9500), 10); assert.equal(duelPoints(true, 50000), 10); assert.equal(duelPoints(false, 100), 0); });
