// R44 #8 in-chat mini-games: rules, OFF by default, every game routed with root + board testIDs (vibeloop6 games_check.mjs).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { GAMES, gamesOn, gridPlay, gridWinner, hunch, memoryDeck, isPair, QUIZ, quizStep } from '../src/lib/games.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('OFF unless exactly true', () => { assert.equal(gamesOn({}), false); assert.equal(gamesOn({ chatGames: 1 }), false); assert.equal(gamesOn({ chatGames: true }), true); });
test('three in a row: turns, wins, draws, no move after a win', () => {
  let b = Array(9).fill(''); for (const i of [0, 3, 1, 4, 2]) b = gridPlay(b, i);
  assert.equal(gridWinner(b), 'X'); assert.deepEqual(gridPlay(b, 8), b); assert.deepEqual(gridPlay(Array(9).fill(''), 4)[4], 'X');
  assert.equal(gridWinner(['X', 'O', 'X', 'X', 'O', 'O', 'O', 'X', 'X']), 'draw');
});
test('number hunch', () => { assert.equal(hunch(50, 50), 'right'); assert.equal(hunch(50, 10), 'higher'); assert.equal(hunch(50, 90), 'lower'); });
test('pair up: 16 cards, 8 pairs, same seed same board', () => {
  const d = memoryDeck(7); assert.equal(d.length, 16); assert.deepEqual(d, memoryDeck(7)); assert.equal(new Set(d).size, 8);
  const j = d.indexOf(d[0], 1); assert.equal(isPair(d, 0, j), true); assert.equal(isPair(d, 0, 0), false);
});
test('team quiz: teams alternate, right answers score', () => {
  let st = { i: 0, score: [0, 0] as [number, number] }; st = quizStep(st, QUIZ[0].ok); st = quizStep(st, (QUIZ[1].ok + 1) % 3);
  assert.deepEqual(st.score, [1, 0]); assert.equal(st.i, 2);
});
test('every game: a route, a web screenshot entry, root and board testIDs; console entry in chat; plain views only', () => {
  const screens = read('screens/Games.tsx'); const routes = read('navigation/routes.ts');
  for (const g of GAMES) { assert.match(screens, new RegExp(`export function ${g.route}\\(`)); assert.match(routes, new RegExp(`name: '${g.route}'`)); assert.match(screens, new RegExp(`testID="game-${g.id}"`)); assert.match(screens, new RegExp(`testID="game-${g.id}-board"`)); }
  assert.match(routes, /name: 'GameConsole'/); assert.match(screens, /testID=\{`game-tile-\$\{g\.id\}`\}/);   // vibeloop6 clicks these for the in-page mount/unmount check assert.match(read('chat/screens/Chats.tsx'), /gamesOnNow \? <CChip[^\n]*navigate\('GameConsole'/);
  assert.doesNotMatch(screens, /canvas|WebGL|Canvas|three|Skia/);
  assert.match(screens, /nothing is sent to the chat/); assert.match(screens, /useEffect\(\(\) => stop, \[\]\)/); assert.match(screens, /onPress=\{\(\) => \{ stop\(\); setSeed/);
});
test('R44 #5 one chat list: Glow buttons open the pair chat labelled glow; the list badges it; no second chat system', () => {
  const u = fs.readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8');
  assert.match(u, /newConv\(members: string\[\], title\?: string, module: 'hush' \| 'glow' = 'hush'\)/); assert.match(u, /'\/conv', \{ members, title, module \}/);
  assert.match(fs.readFileSync(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'), /newConv\(\[id\], undefined, 'glow'\)/);
  assert.match(fs.readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8'), /newConv\(\[sp\.by\], undefined, 'glow'\)/);
  assert.match(fs.readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /c\.module === 'glow' \?/);
});
