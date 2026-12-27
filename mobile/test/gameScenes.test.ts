// The drawn games: the picture follows the rules, never the other way round.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { SKILL, points, type SkillId } from '../src/lib/games5/skill.ts';
import { boatX, COINS, flight, pickCoin, VH, VW } from '../src/lib/games5/skillScene.ts';
import { RACE, raceMove, raceNew, throwValue, type RaceId } from '../src/lib/games5/race.ts';
import { BOARD, cellOf, crowd, openCowries, walk } from '../src/lib/games5/raceBoard.ts';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
const ids = Object.keys(SKILL) as SkillId[];
test('every throw of the nine games is a path in the picture, with times in order', () => {
  for (const id of ids) for (const acc of [0, 0.2, 0.5, 0.6, 0.8, 0.9, 1]) for (let had = 0; had <= (id === 'paperboat' ? 60 : SKILL[id].rounds); had++) { const f = flight(id, { k: 1, acc, had });
    for (const keys of [f.a, f.b ?? []]) keys.forEach((q, i) => { assert.ok(q.x >= 0 && q.x <= VW && q.y >= 0 && q.y <= VH, `${id} ${acc} ${had}: ${q.x},${q.y}`); if (i) assert.ok(q.t > keys[i - 1].t, id); });
    assert.equal(f.a[0].t, 0); assert.equal(f.a[f.a.length - 1].t, 1); assert.ok(f.ms <= 1300); }
});
test('a miss looks different from a hit, and moves nothing else', () => {
  for (const id of ids) { const hit = flight(id, { k: 1, acc: 1, had: 0 }), miss = flight(id, { k: 1, acc: 0, had: 0 }); assert.notDeepEqual(hit.a, miss.a, id); assert.equal(miss.b, undefined, id); assert.ok(points(id, 1) > 0); }
  const far = (acc: number) => flight('gillidanda', { k: 1, acc, had: 0 }).a.at(-1)!.x; assert.ok(far(1) > far(0.5) && far(0.5) > far(0.1)); assert.ok(boatX(60) > boatX(30) && boatX(-5) === boatX(0));
});
test('pocket carrom takes the coin the points speak of, and never the same one twice', () => {
  assert.equal(pickCoin([], 50), 8); assert.equal(pickCoin([], 20) % 2, 1); assert.equal(pickCoin([], 10) % 2, 0); assert.notEqual(pickCoin([], 10), 8);
  const gone: number[] = []; for (let i = 0; i < 9; i++) gone.push(pickCoin(gone, [50, 20, 10][i % 3])); assert.equal(new Set(gone).size, COINS.length);
});
test('both boards: one closed way over every square but the middle, each square once, the same from both sides', () => {
  for (const id of ['ashtachamma', 'chowkabara'] as RaceId[]) { const { n, way } = BOARD[id], len = RACE[id].len; assert.equal(way.length, len); assert.equal(new Set(way.map(c => c.join())).size, len); assert.ok(!way.some(c => c[0] === (n - 1) / 2 && c[1] === (n - 1) / 2));
    way.forEach((c, i) => { const d = way[(i + 1) % len]; assert.equal(Math.abs(c[0] - d[0]) + Math.abs(c[1] - d[1]), 1, `${id} ${i}`); assert.ok(c.every(v => v >= 0 && v < n)); const o = way[(i + len / 2) % len]; assert.deepEqual([...o], [n - 1 - c[0], n - 1 - c[1]]); }); }
});
test('two pawns meet on the board exactly when the rules send one out', () => {
  for (const id of ['ashtachamma', 'chowkabara'] as RaceId[]) { const len = RACE[id].len; for (let a = 0; a < len; a++) for (let b = 0; b < len; b++) { const same = String(cellOf(id, 2, 0, a)) === String(cellOf(id, 2, 1, b)); if (!a) continue;
    const r = { ...raceNew(id, 2), pawns: [[a - 1, -1, -1, -1], [b, -1, -1, -1]] }, after = raceMove(r, 0, 1), sent = after.pawns[1][0] === -1; if (sent) assert.ok(same, `${id} ${a} ${b}`); else if (same) assert.ok(RACE[id].safe.includes((a) % len), `${id} ${a} ${b}`); } }
});
test('a pawn walks square by square, stands in the middle when done, and shares a square', () => {
  assert.equal(walk('ashtachamma', 2, 0, 3, 7).length, 4); assert.deepEqual([...walk('ashtachamma', 2, 1, 20, 24).at(-1)!], [2, 2]); assert.equal(walk('ashtachamma', 2, 0, -1, 0).length, 1); assert.deepEqual(walk('ashtachamma', 2, 0, 5, -1), []);
  const r = { ...raceNew('chowkabara', 2), pawns: [[4, 4, -1, -1], [-1, -1, -1, -1]] }; assert.deepEqual(crowd(r, 0, 1), { i: 1, of: 2 }); assert.deepEqual(crowd(r, 1, 0), { i: 0, of: 1 });
  for (let up = 0; up <= 4; up++) assert.equal(openCowries(throwValue(up)), up);
});
test('the pictures are drawn in code, move as transforms, and stand still with Reduce Motion', () => {
  for (const f of ['components/SkillScene.tsx', 'components/RaceBoard.tsx']) { const s = src(f); assert.doesNotMatch(s, /require\(|<Image|https?:|\.png|\.svg'/, f); assert.match(s, /useNativeDriver: Platform\.OS !== 'web'/, f); assert.match(s, /still = useReduceMotion\(\)/, f); assert.match(s, /if \([^)]*still/, f); }
  const g = src('screens/Games5c.tsx'); assert.match(g, /<SkillScene /); assert.match(g, /<RaceBoard /); assert.doesNotMatch(g, /'home'/);
});
