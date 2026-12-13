// CodeQL round 4: the games-switch regex, anchored, keeps the same meaning.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { isGameSwitch } from '../src/switchState';
test('game switches and only them', () => {
  for (const k of ['games', 'game_chess', 'gameRewards', 'brandGames']) assert.ok(isGameSwitch(k), k);
  for (const k of ['gamerTag', 'xgames', 'brandGamesx']) assert.ok(!isGameSwitch(k), k);
});
