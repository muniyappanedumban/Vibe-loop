// R44 #8 games across phones: the app only sends moves the server can take, says "someone moved first" on 409, OFF by default.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { validMove, myTurn, STALE, type ChatGame } from '../src/lib/chatGames.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const g = (o: Partial<ChatGame>): ChatGame => ({ id: 'g', convId: 'c', game: 'line3', players: ['a', 'b'], version: 1, status: 'open', state: { cells: [null, 0, null, null, null, null, null, null, null] }, ...o });
test('moves', () => {
  assert.equal(validMove(g({}), 0), true); assert.equal(validMove(g({}), 1), false); assert.equal(validMove(g({}), 9), false); assert.equal(validMove(g({ status: 'done' }), 0), false);
  assert.equal(validMove(g({ game: 'guess', state: {} }), 50), true); assert.equal(validMove(g({ game: 'guess', state: {} }), 0), false);
  assert.equal(validMove(g({ game: 'chain', state: {} }), 'mango'), true); assert.equal(validMove(g({ game: 'chain', state: {} }), 'two words'), false);
});
test('nobody moves until the seats are filled (server: Waiting for a second player)', async () => { const { waitingForPlayers } = await import('../src/lib/chatGames.ts'); const one = g({ players: ['a'], seats: 2, turn: 'a' }); assert.equal(waitingForPlayers(one), true); assert.equal(myTurn(one, 'a'), false); assert.equal(waitingForPlayers(g({ seats: 2 })), false);
  assert.equal(waitingForPlayers(g({ game: 'chain', players: ['a'], seats: 12, state: {} })), false);   // seats is a maximum (vibeloop2 HIGH)
  assert.equal(waitingForPlayers(g({ game: 'line3', players: ['a'], seats: 2, minPlayers: 3 })), true); });
test('turns', () => { assert.equal(myTurn(g({ turn: 'a' }), 'a'), true); assert.equal(myTurn(g({ turn: 'b' }), 'a'), false); });
test('the server decides; stale moves are refetched; OFF gate; entry from the chat', () => {
  const s = __RFS(new URL('../src/chat/screens/ChatGames.tsx', import.meta.url), 'utf8');
  assert.match(s, /e\?\.status === 409\) \{ show\(e\?\.message \|\| STALE\); load\(\);/); assert.match(s, /version: g\.version, move: m/); assert.match(s, /onEvent\('game\.updated'/);
  assert.match(s, /Games are turned off by VibeLoop\./); assert.equal(STALE, 'Someone moved first. Here is the game now.');
  assert.match(__RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /navigate\('ChatGamesList', \{ convId: c\.id \}\)/);
});
