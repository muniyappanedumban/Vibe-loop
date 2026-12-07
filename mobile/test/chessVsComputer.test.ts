// R79 (owner): Chess vs the computer at the hardest level only. The server (chess_ai, POST /games/computer) judges; the app draws its state.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { chessNew, fromServer, legal, play } from '../src/lib/games16/chess';
const START = ['rnbqkbnr', 'pppppppp', '', '', '', '', 'PPPPPPPP', 'RNBQKBNR'];   // backend/app/game_rules/chess.py
const serverStart = () => { const board: Record<string, string> = {}; START.forEach((row, i) => [...row].forEach((ch, f) => { board['abcdefgh'[f] + (8 - i)] = ch; }));
  return { board, side: 'w', castle: 'KQkq', ep: null, half: 0, full: 1, log: [] }; };
test('the server start position reads as the app start position', () => {
  const s = fromServer(serverStart()), n = chessNew(); assert.deepEqual(s.b, n.b); assert.equal(s.white, true); assert.equal(s.castle, 'KQkq'); assert.deepEqual(legal(s).sort(), legal(n).sort());
});
test('side, en passant square, castling and last move come across', () => {
  const st: any = serverStart(); st.board.e4 = 'P'; delete st.board.e2; st.side = 'b'; st.ep = 'e3'; st.castle = 'Kq'; st.log = [{ by: 'u1', uci: 'e2e4' }];
  const s = fromServer(st); assert.equal(s.white, false); assert.equal(s.ep, 20); assert.equal(s.castle, 'Kq'); assert.deepEqual(s.history, ['e2e4']);
  assert.deepEqual(s.b, play(chessNew(), 'e2e4').b);
});
test('a junk state never throws and gives an empty board', () => {
  for (const bad of [null, undefined, {}, { board: 5, castle: 7, ep: 'z9', log: 'x' }]) assert.doesNotThrow(() => fromServer(bad));
  assert.equal(fromServer({ board: { e9: 'K', a1: 'X', b2: 'Q' } }).b.filter(Boolean).join(''), 'Q');
});
const src = readFileSync(new URL('../src/screens/games16/Chess.tsx', import.meta.url), 'utf8');
test('the screen starts a server game with no level, sends moves with the version, and keeps pass-the-phone', () => {
  assert.match(src, /call<any>\('POST', '\/games\/computer', \{ game: 'chess' \}\)/);   // no level: the server always uses its hardest
  assert.doesNotMatch(src, /level\s*:|difficulty|['"](Easy|Medium|Hard)['"]/i);   // no level sent, no picker
  assert.match(src, /\/games\/\$\{cpu\.id\}\/move`, \{ version: cpu\.version, move \}/); assert.match(src, /sendCpu\(\{ uci: m \}\)/); assert.match(src, /sendCpu\(\{ resign: true \}\)/);
  assert.match(src, /pass_the_phone/); assert.match(src, /game_chess === true/);
});

// the pure helpers, copied out of the screen (it imports react-native)
const fn = (name: string, end: string) => { const a = src.indexOf(name); return src.slice(a, src.indexOf(end, a)); };
const forgetOn = new Function('return ' + fn('export const forgetOn = ', ';\n').replace('export const forgetOn = ', '').replace('(e: any)', '(e)'))();
test('the stored game is forgotten only when the server says it is gone (vibeloop7 read: no lockout)', () => {
  assert.equal(forgetOn({ status: 404 }), true); assert.equal(forgetOn({ status: 410 }), true);
  for (const e of [{ status: 0 }, { status: 500 }, { status: 503 }, { status: 409 }, new Error('Network request failed'), undefined]) assert.equal(forgetOn(e), false);
  assert.match(src, /catch\(e => \{ if \(forgetOn\(e\)\) AsyncStorage\.removeItem\(CPU_KEY\)/);
});
test('result words: "You win", a name "wins"', () => {
  const body = fn('export function cpuResult', '\n}\n') + '\n}';
  const cpuResult = new Function(body.replace(/export function cpuResult\([^)]*\): string \{/, 'return function (r, names) {').replace(/const who = /, 'const who = ').replace(/\}$/, '') + '}')();
  assert.equal(cpuResult({ winner: 'u1', reason: 'checkmate' }, ['You', 'Computer']), 'You win (checkmate)');
  assert.equal(cpuResult({ winner: 'computer', reason: 'checkmate' }, ['You', 'Computer']), 'Computer wins (checkmate)');
  assert.equal(cpuResult({ winner: 'u1' }, ['Asha', 'Computer']), 'Asha wins');
  assert.equal(cpuResult({ draw: true, reason: 'stalemate' }, ['You', 'Computer']), 'Draw: stalemate');
});
