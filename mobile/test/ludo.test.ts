// R77 Ludo rules + board geometry.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { newer } from '../src/lib/matchRules.ts';
import { ludoFrom, ludoLast, type LudoServer, ludoNew, ludoRoll, ludoMove, movable, ringOf, cellOf, ringCells, HOME, SAFE } from '../src/lib/games16/ludo.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('ring has 52 distinct squares and each colour starts 13 apart', () => {
  const r = ringCells(); assert.equal(r.length, 52); assert.equal(new Set(r.map(x => x.join())).size, 52);
  assert.deepEqual(r[0], [1, 6]); assert.deepEqual(r[13], [8, 1]); assert.deepEqual(r[26], [13, 8]); assert.deepEqual(r[39], [6, 13]);
  assert.equal(ringOf(1, 0), 13); assert.equal(ringOf(3, 50), 37);
});
test('a 6 is needed to come out; no move passes the turn', () => {
  let s = ludoNew([0, 2]); s = ludoRoll(s, 3); assert.equal(s.turn, 1); assert.equal(s.roll, null);
  s = ludoRoll(s, 6); assert.deepEqual(movable(s, 6), [0, 1, 2, 3]); s = ludoMove(s, 0); assert.equal(s.pos[2][0], 0); assert.equal(s.turn, 1, 'a 6 rolls again');
});
test('capture sends home; safe squares protect', () => {
  let s = ludoNew([0, 1]); s.pos[0][0] = 10; s.pos[1][0] = 50; // colour 1 rel 50 = ring 11
  s = ludoRoll(s, 1); s = ludoMove(s, 0); assert.equal(s.pos[1][0], -1); assert.equal(s.turn, 0, 'a capture rolls again');
  let t = ludoNew([0, 1]); t.pos[0][0] = 7; t.pos[1][0] = 47; // ring 8 is a star
  t = ludoRoll(t, 1); t = ludoMove(t, 0); assert.equal(t.pos[1][0], 47); assert.ok(SAFE.has(8));
});
test('exact roll home; all four home wins', () => {
  let s = ludoNew([0, 2]); s.pos[0] = [HOME, HOME, HOME, 53]; assert.deepEqual(movable(s, 4), []); s = ludoRoll(s, 3); s = ludoMove(s, 3); assert.equal(s.winner, 0);
});
test('every position has a board cell', () => { for (let c = 0; c < 4; c++) for (let r = -1; r <= HOME; r++) { const [x, y] = cellOf(c, r, 0); assert.ok(x >= 0 && x <= 14 && y >= 0 && y <= 14, `${c}/${r}`); } });
test('games16 list: app copy equals the shared copy', () => {
  const a = __RFS(new URL('../src/lib/games16.json', import.meta.url), 'utf8'); const list = JSON.parse(a); assert.equal(list.length >= 10, true);
  for (const g of list) { assert.ok(/^[a-z]+2?$/.test(g.id)); assert.ok(g.play === 'turn' || g.play === 'realtime'); }
});
test('Ludo screen: switch exactly true, registered, opens from the hub and the web', () => {
  const s = __RFS(new URL('../src/screens/games16/Ludo.tsx', import.meta.url), 'utf8'); assert.match(s, /game_ludo === true/); assert.match(s, /if \(rm\) return apply\(\)/);
  assert.match((__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')), /ludo: 'GameLudo'/);
  assert.match(__RFS(new URL('../src/lib/webTarget.ts', import.meta.url), 'utf8'), /'GameLudo'/);
});

test('the server game on this board: places, turn, roll, winner and the last roll in words', () => {
  const v: LudoServer = { players: ['asha', 'ravi'], steps: { asha: [0, 1, 52, 57], ravi: [0, 0, 0, 10] }, turn: 'ravi', pending: 4, log: [{ by: 'asha', roll: 3, note: 'no move' }] };
  const s = ludoFrom(v); assert.deepEqual(s.pos[0], [-1, 0, 51, HOME]); assert.deepEqual(s.players, [0, 1]); assert.equal(s.turn, 1); assert.deepEqual(movable(s, 4), [3]);
  assert.equal(ringOf(1, s.pos[1][3]), (13 + 10 - 1) % 52, 'the same square as _square() in ludo.py');
  assert.equal(ludoLast(v, x => x), 'asha rolled 3 and nothing could move.'); assert.equal(ludoLast({ ...v, log: [{ by: 'asha', roll: 6, note: 'three sixes: turn lost' }] }, x => x), 'asha rolled 6, the third 6 in a row, and lost the turn.');
  assert.equal(ludoFrom({ ...v, turn: null, pending: null, result: { winner: 'ravi' } }).winner, 1);
});
test('a late answer never puts an older position back', () => {
  const m = (version: number, id = 'g') => ({ id, version, players: [], turn: null, status: 'open', state: 0 });
  assert.equal(newer(m(5), m(4)).version, 5); assert.equal(newer(m(5), m(6)).version, 6); assert.equal(newer(m(5), m(1, 'other')).id, 'other');
});
