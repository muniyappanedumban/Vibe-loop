// R51 batch 3 rules: the timing-meter skill games, race boards, team rounds, letter chains, pixel drawing.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { SKILL, skNew, skTap, accuracy, meterAt, type SkillId } from '../src/lib/games5/skill.ts';
import { raceNew, raceMove, throwValue, RACE } from '../src/lib/games5/race.ts';
import { kabaddiRaid, khoTag, lagoriKnock, lagoriRebuilt, addScore } from '../src/lib/games5/team.ts';
import { chains, lastLetter, firstLetter } from '../src/lib/games5/words.ts';
import { pixNew, pixToggle, pixClear } from '../src/lib/games5/pixel.ts';
test('meter: centre is perfect, outside the band is 0, the wave stays 0–100', () => {
  for (const id of Object.keys(SKILL) as SkillId[]) { const [a, b] = SKILL[id].target; assert.equal(accuracy(id, (a + b) / 2), 1, id); assert.equal(accuracy(id, 0), 0, id); }
  for (let t = 0; t < 4000; t += 37) { const m = meterAt(t); assert.ok(m >= 0 && m <= 100); }
});
test('skill rounds end; five stones and nondi end on a miss when solo; scores never go below 0', () => {
  let s = skNew('gillidanda'); for (let k = 0; k < 3; k++) s = skTap(s, 50); assert.equal(s.over, true); assert.equal(s.score[0], 120); assert.equal(skTap(s, 50), s);
  assert.equal(skTap(skNew('fivestones'), 0).over, true); assert.equal(skTap(skNew('paperboat'), 0).score[0], 0);
  let d = skNew('kancha', 2); d = skTap(d, 50); assert.equal(d.turn, 1); d = skTap(d, 50); assert.equal(d.round, 1);
});
test('race boards: enter on 4/8 only, exact home, capture outside safe squares, extra throw on 4/8', () => {
  assert.equal(throwValue(0), 8); assert.equal(throwValue(3), 3);
  let r = raceNew('ashtachamma'); r = raceMove(r, 0, 2); assert.equal(r.pawns[0][0], -1); assert.equal(r.turn, 1);
  r = raceNew('ashtachamma'); r = raceMove(r, 0, 4); assert.equal(r.pawns[0][0], 0); assert.equal(r.turn, 0);
  r = { ...raceNew('ashtachamma'), pawns: [[22, -1, -1, -1], [-1, -1, -1, -1]] }; assert.equal(raceMove(r, 0, 3), r);
  r = { ...raceNew('ashtachamma'), pawns: [[1, -1, -1, -1], [-1, -1, -1, -1]], turn: 0 }; const len = RACE.ashtachamma.len;
  const other = (2 + 0 * len) ; void other; // player 1 starts half a round later on a 2-player board
  r = { ...r, pawns: [[1, -1, -1, -1], [len / 2 + 2 - len / 2, -1, -1, -1]] };   // a pawn of player 1 at its step 2 sits on square 14
  const hit = raceMove({ ...r, pawns: [[13, -1, -1, -1], [2, -1, -1, -1]] }, 0, 1); assert.equal(hit.pawns[1][0], -1);
  const safe = raceMove({ ...r, pawns: [[11, -1, -1, -1], [0, -1, -1, -1]] }, 0, 1); assert.equal(safe.pawns[1][0], 0);
  const win = raceMove({ ...raceNew('ashtachamma'), pawns: [[len, len, len, len - 2], [0, 0, 0, 0]] }, 3, 2); assert.equal(win.winner, 0);
});
test('team rounds', () => {
  assert.deepEqual(kabaddiRaid(3, 1), { raider: 2, defence: 0 }); assert.deepEqual(kabaddiRaid(1, 2), { raider: 0, defence: 1 });
  assert.equal(khoTag(2, 2), true); assert.equal(lagoriKnock(1), 7); assert.equal(lagoriRebuilt(5, 9), false); assert.deepEqual(addScore([1, 2], 1, 3), [1, 5]);
});
test('letter chains in any script', () => {
  assert.equal(chains('mango', 'orange'), true); assert.equal(chains('mango', 'apple'), false); assert.equal(chains('', 'x'), true);
  assert.equal(lastLetter('Hello!'), 'o'); assert.equal(firstLetter('  "Om'), 'o'); assert.equal(firstLetter('काम'), 'का'); assert.equal(lastLetter('நம்ம'), 'ம');
});
test('pixel drawing', () => { const p = pixToggle(pixNew(16), 5); assert.equal(p.on[5], true); assert.equal(pixToggle(p, 999), p); assert.equal(pixClear(p).on.some(Boolean), false); });
