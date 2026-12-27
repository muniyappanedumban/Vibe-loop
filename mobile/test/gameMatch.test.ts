// Football and Cricket on two phones: the server's rules give exactly what the app shows, for every kick and every ball.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { kick } from '../src/lib/games16/football'; import { delivery, play } from '../src/lib/games16/cricket';
const py = (code: string) => JSON.parse(execFileSync('python3', ['-c', `import json\nfrom app.game_rules import football, cricket\n${code}`], { cwd: fileURLToPath(new URL('../../backend', import.meta.url)), encoding: 'utf8', maxBuffer: 1 << 26, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } }));
test('football: every zone and power', () => {
  const server = py('print(json.dumps([football.kick(c, r, p / 100) for c in range(3) for r in range(3) for p in range(101)]))'); let i = 0;
  for (const col of [0, 1, 2] as const) for (const row of [0, 1, 2] as const) for (let p = 0; p <= 100; p++) assert.deepEqual(server[i++], kick({ col, row }, p / 100));
});
test('cricket: every ball and timing', () => {
  const server = py('print(json.dumps([cricket.play(n, t) for n in range(24) for t in [None, *range(0, 1000, 3)]]))'); let i = 0;
  for (let n = 0; n < 24; n++) for (const t of [null, ...Array.from({ length: 334 }, (_, k) => k * 3)]) assert.deepEqual(server[i++], play(delivery(n), t), `ball ${n}, tap ${t}`);
});
import { PHONE_SCREEN, boardOf, boardStep, enoughFor, inChat, matchLine } from '../src/lib/phoneGames';
import { readFileSync } from 'node:fs';
test('every two-phone game has a screen that takes the game id; others are never offered in a chat', () => {
  const routes = readFileSync(new URL('../src/navigation/routes.ts', import.meta.url), 'utf8');
  for (const s of Object.values(PHONE_SCREEN)) assert.ok(routes.includes(`'${s}'`), s);
  assert.ok(inChat('chess') && inChat('wordchain')); assert.equal(inChat('memory'), false);
});
test('the line above the board', () => {
  const g = (state: any, status = 'open') => ({ status, state }); const P = { players: ['a', 'b'] };
  assert.equal(matchLine(null, false, 'a', 'Asha'), 'Loading…'); assert.equal(matchLine(g({ _wait: 'x' }), false, 'a', 'Asha'), 'Waiting for players.');
  assert.equal(matchLine(g(P), true, 'a', 'Asha'), 'Your turn'); assert.equal(matchLine(g(P), false, 'a', 'Asha'), 'Waiting for Asha');
  assert.equal(matchLine(g({ ...P, result: { winner: 'b' } }, 'done'), false, 'a', 'Asha'), 'Asha wins'); assert.equal(matchLine(g({ ...P, result: { draw: true } }, 'done'), false, 'a', 'Asha'), 'A draw');
  assert.equal(matchLine(g(P, 'done'), false, 'a', 'Asha'), 'This game is over');
});
test('what a person can do with a game in their chat', () => {
  assert.equal(boardOf('toString'), null); assert.equal(boardOf('line3'), null); assert.equal(boardOf('football')?.route, 'GameFootball');
  assert.deepEqual([['a'], ['b'], ['a', 'b'], ['b', 'c']].map(players => boardStep({ players, seats: 2 }, 'a')), ['wait', 'join', 'play', 'full']);
  assert.deepEqual([['a'], ['a', 'b'], ['b', 'c'], ['b', 'c', 'd', 'e']].map(players => boardStep({ players, seats: 4, minPlayers: 2 }, 'a')), ['wait', 'play', 'join', 'full']);   // Ludo
});
test('every two-phone game offers Find a player on its own screen', () => {
  for (const [id, f] of Object.entries({ chess: 'games16/Chess', ludo: 'games16/Ludo', carrom: 'games16/Carrom', football: 'games16/Football', cricket: 'games16/Cricket', badminton: 'games16/Badminton', volleyball: 'games16/Volleyball', mokshapatam: 'MokshaPatam' })) { assert.ok(id in PHONE_SCREEN, id); assert.ok(readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8').includes(`<FindPlayer game="${id}"`), f); assert.ok(readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8').includes('<GamePlayers '), f); }
});
test('two people are enough for a game of two phones, four for two against two', () => {
  assert.deepEqual([enoughFor('chess', 2), enoughFor('chess'), enoughFor('ludo', 1), enoughFor('badminton4', 3), enoughFor('badminton4', 4)], [true, true, false, false, true]);
});
