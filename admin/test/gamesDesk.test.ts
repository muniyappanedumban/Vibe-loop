// R51: the games desk lists what the server's registry returns (never its own list), every game switch is features.game_<id> (OFF until
// exactly true), and a mode change always carries a reason.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync('src/pages/GamesDesk.tsx', 'utf8');
test('games come from the server registry', () => { assert.match(src, /api<Game\[\]>\('\/games\/registry'\)/); assert.doesNotMatch(src, /nondi|pallanguzhi/i); });
test('one switch per game, the master above them', () => { assert.match(src, /`game_\$\{g\.id\}`/); assert.match(src, /'chatGames'/); });
test('a mode change sends a reason and waits for one', () => { assert.match(src, /reason: reason\.trim\(\)/); assert.match(src, /disabled=\{busy \|\| !ok\}/); });
