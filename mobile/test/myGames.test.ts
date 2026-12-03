import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mineNow, routeOff } from '../src/lib/myGames.ts';
const R = { chess: 'GameChess', snakeladder: 'GameSnakes', mokshapatam: 'GameSnakes' };
test('off for oneself is off, also for the old chat games the server keeps open', () => { assert.equal(mineNow({ id: 'tictactoe', open: true, mine: false }, {}).open, false); assert.equal(mineNow({ id: 'chess', open: true, mine: true }, {}).open, true); });
test('a game the admin turned off is never offered to turn back on; one the person turned off is', () => {
  assert.equal(mineNow({ id: 'chess', open: false, mine: false }, {}).admin, false); assert.equal(mineNow({ id: 'chess', open: false, mine: false }, { game_chess: true }).admin, true);
});
test('a screen closes only when every game on it is off; not known = open', () => {
  assert.deepEqual(routeOff('GameChess', R, { chess: false }), ['chess']); assert.deepEqual(routeOff('GameChess', R, {}), []);
  assert.deepEqual(routeOff('GameSnakes', R, { snakeladder: false, mokshapatam: true }), []); assert.deepEqual(routeOff('GameSnakes', R, { snakeladder: false, mokshapatam: false }), ['snakeladder', 'mokshapatam']);
});
test('every game screen goes through the one wrapper, after the last game is registered', () => {
  const s = readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8'); const at = s.indexOf('withMyGame(r, LOCAL_ROUTE'); assert.ok(at > 0); assert.doesNotMatch(s.slice(at), /Object\.assign\(ADDON_SCREENS, \{[^}]*\bGame[A-Z]/);
});
