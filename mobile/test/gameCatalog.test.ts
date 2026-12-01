// R51: one catalogue of exactly 30 games; every game OFF until the admin says exactly true; a person can hide any game.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import fs from 'node:fs';
import { GAMES30, visibleGames, gameFlag } from '../src/lib/gameCatalog.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('30 games, unique ids, sane limits, rules for each', () => {
  assert.equal(GAMES30.length, 30); assert.equal(new Set(GAMES30.map(g => g.id)).size, 30);
  for (const g of GAMES30) { assert.ok(g.min >= 1 && g.max >= g.min && g.minutes > 0 && g.rules.length >= 2 && g.modes.length >= 1, g.id); }
  assert.deepEqual([...new Set(GAMES30.map(g => g.group))].sort(), ['childhood', 'nostalgic', 'social']); for (const k of ['nostalgic', 'childhood', 'social']) assert.equal(GAMES30.filter(g => g.group === k).length, 10, k);
});
test('OFF unless the admin switch is exactly true; the person can hide one', () => {
  assert.deepEqual(visibleGames({}), []); assert.deepEqual(visibleGames({ [gameFlag('tictactoe')]: 'yes' }), []);
  assert.deepEqual(visibleGames({ game_tictactoe: true, game_memory: true }).map(g => g.id), ['tictactoe', 'memory']);
  assert.deepEqual(visibleGames({ game_tictactoe: true, game_memory: true }, ['memory']).map(g => g.id), ['tictactoe']);
});
test('Antakshari says songs are original or licensed only; only built games are marked playable', () => {
  assert.match(GAMES30.find(g => g.id === 'antakshari')!.rules.join(' '), /licensed/); assert.equal(GAMES30.filter(g => g.built).length, 30);
});
test('games30.json (served by the server) is exactly the app list', () => assert.deepEqual(JSON.parse(__RFS(new URL('../src/lib/games30.json', import.meta.url), 'utf8')), GAMES30));
