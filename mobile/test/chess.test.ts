// R77 Chess rules: perft counts (the standard check for a move generator), special moves, mate.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { chessNew, legal, play, status, sq, type Chess } from '../src/lib/games16/chess.ts';
const perft = (s: Chess, d: number): number => (d === 0 ? 1 : legal(s).reduce((n, m) => n + perft(play(s, m), d - 1), 0));
test('perft from the start: 20, 400, 8902', () => { const s = chessNew(); assert.equal(perft(s, 1), 20); assert.equal(perft(s, 2), 400); assert.equal(perft(s, 3), 8902); });
test("fool's mate is checkmate", () => { let s = chessNew(); for (const m of ['f2f3', 'e7e5', 'g2g4', 'd8h4']) s = play(s, m); assert.equal(status(s), 'checkmate'); });
test('castling, en passant, promotion', () => {
  let s = chessNew(); for (const m of ['e2e4', 'a7a6', 'g1f3', 'a6a5', 'f1c4', 'a5a4']) s = play(s, m); assert.ok(legal(s).includes('e1g1')); s = play(s, 'e1g1'); assert.equal(s.b[sq('g1')], 'K'); assert.equal(s.b[sq('f1')], 'R');
  let e = chessNew(); for (const m of ['e2e4', 'a7a6', 'e4e5', 'd7d5']) e = play(e, m); assert.ok(legal(e).includes('e5d6')); e = play(e, 'e5d6'); assert.equal(e.b[sq('d5')], '');
  const p: Chess = { b: Array(64).fill(''), white: true, castle: '', ep: null, half: 0, full: 1, history: [] }; p.b[sq('a7')] = 'P'; p.b[sq('e1')] = 'K'; p.b[sq('h8')] = 'k';
  const q = play(p, 'a7a8'); assert.equal(q.b[sq('a8')], 'Q');
});
test('illegal moves change nothing', () => { const s = chessNew(); assert.equal(play(s, 'e2e5'), s); assert.equal(play(s, 'e7e5'), s); });
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Chess screen: switch exactly true; registered; moves in UCI', () => {
  const s = __RFS(new URL('../src/screens/games16/Chess.tsx', import.meta.url), 'utf8'); assert.match(s, /game_chess === true/); assert.match(s, /play\(s, name\(sel\) \+ name\(i\)\)/);
  assert.match((__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')), /chess: 'GameChess'/);
});
test('every square is a real button over the drawing (SVG onPress can miss clicks on the web)', () => {
  const s = __RFS(new URL('../src/screens/games16/Chess.tsx', import.meta.url), 'utf8'); assert.ok(s.includes('<Pressable key={`b${i}`}'));
});
