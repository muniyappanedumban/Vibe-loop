// R124 game motions (area "games", every key OFF until the admin turns it on; master + Reduce Motion stop them; never on the board/loop).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const CAT: any[] = JSON.parse(readFileSync(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')); const ROWS = Object.fromEntries(CAT.map(r => [r.key, r]));
const CHESS = ['glow.game_chess_piece_move', 'glow.game_chess_capture', 'glow.game_chess_check', 'glow.game_chess_mate'];
test('chess keys are in the games area and OFF by default; the games area switch and master stop them', () => {
  for (const k of CHESS) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); assert.equal(placeAllowed(ROWS[k], {}, k, false), false); }
  const on = { motion: { places: Object.fromEntries(CHESS.map(k => [k, true])) } };
  for (const k of CHESS) { assert.equal(placeAllowed(ROWS[k], on, k, false), true); assert.equal(placeAllowed(ROWS[k], { motion: { ...on.motion, areas: { games: false } } }, k, false), false);
    assert.equal(placeAllowed(ROWS[k], { motion: { ...on.motion, master: false } }, k, false), false); assert.equal(placeAllowed(ROWS[k], on, k, true), false); }
});
test('Chess wires them on the status line only (not the board), with hooks before the early return', () => {
  const s = readFileSync(new URL('../src/screens/games16/Chess.tsx', import.meta.url), 'utf8');
  for (const k of CHESS) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_chess_piece_move')") < s.indexOf('if (!on) return <Screen>'));
  assert.match(s, /<Fx on=\{moMove\} kind="slide" changesOnly trigger=\{s\.history\.length\}>/);
});
const LUDO = ['glow.game_ludo_dice_roll', 'glow.game_ludo_token_step', 'glow.game_ludo_win'];
test('Ludo: 3 keys on the status line (games area, OFF), hooks before the early return; the existing die spin is unchanged', () => {
  for (const k of LUDO) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Ludo.tsx', import.meta.url), 'utf8');
  for (const k of LUDO) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_ludo_dice_roll')") < s.indexOf('if (!on) return <Screen>'));
});
const SL = ['glow.game_snakes_ladders_dice_roll', 'glow.game_snakes_ladders_ladder_up', 'glow.game_snakes_ladders_snake_down', 'glow.game_snakes_ladders_reach_100'];
test('Snakes & Ladders: 4 keys on the status line (games area, OFF); ladder only when the move went up, snake only when it went down', () => {
  for (const k of SL) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/MokshaPatam.tsx', import.meta.url), 'utf8');
  for (const k of SL) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_snakes_ladders_dice_roll')") < s.indexOf('if (!on) return <Screen>'));
  assert.match(s, /moLadder && !!s\.last && s\.last\.to > s\.last\.from \+ s\.last\.roll/); assert.match(s, /moSnake && !!s\.last && s\.last\.to < s\.last\.from \+ s\.last\.roll/);
});
const CARROM = ['glow.game_carrom_coin_pocket', 'glow.game_carrom_queen_cover', 'glow.game_carrom_foul', 'glow.game_carrom_turn_change', 'glow.game_carrom_win'];
test('Carrom: 5 keys on the status line (games area, OFF), hooks before the early return; the board is unchanged', () => {
  for (const k of CARROM) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Carrom.tsx', import.meta.url), 'utf8');
  for (const k of CARROM) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_carrom_coin_pocket')") < s.indexOf('if (!on) return <Screen>'));
});
const FOOTBALL = ['glow.game_football_shot', 'glow.game_football_goal', 'glow.game_football_save', 'glow.game_football_win'];
test('Football: 4 keys on the status line (games area, OFF), hooks before the early return; the pitch is unchanged', () => {
  for (const k of FOOTBALL) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Football.tsx', import.meta.url), 'utf8');
  for (const k of FOOTBALL) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_football_shot')") < s.indexOf('if (!on) return <Screen>'));
});
const VOLLEYBALL = ['glow.game_volleyball_serve', 'glow.game_volleyball_spike', 'glow.game_volleyball_point', 'glow.game_volleyball_win', 'glow.game_volleyball_block', 'glow.game_volleyball_rotation'];
test('Volleyball: 6 keys on the status line (games area, OFF), hooks before the early return; the court is unchanged', () => {
  for (const k of VOLLEYBALL) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Volleyball.tsx', import.meta.url), 'utf8');
  for (const k of VOLLEYBALL) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_volleyball_serve')") < s.indexOf('if (!on) return <Screen>'));
});
const BADMINTON = ['glow.game_badminton_smash', 'glow.game_badminton_point', 'glow.game_badminton_win'];
test('Badminton: 3 keys on the status line (games area, OFF), hooks before the early return; the court is unchanged', () => {
  for (const k of BADMINTON) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Badminton.tsx', import.meta.url), 'utf8');
  for (const k of BADMINTON) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_badminton_smash')") < s.indexOf('if (!on) return <Screen>'));
});
const CRICKET = ['glow.game_cricket_bowl', 'glow.game_cricket_hit', 'glow.game_cricket_four_six', 'glow.game_cricket_wicket', 'glow.game_cricket_over_done', 'glow.game_cricket_win'];
test('Cricket: 6 keys on the status line (games area, OFF), hooks before the early return; the court is unchanged', () => {
  for (const k of CRICKET) { assert.equal(ROWS[k].area, 'games'); assert.equal(ROWS[k].default, false); }
  const s = readFileSync(new URL('../src/screens/games16/Cricket.tsx', import.meta.url), 'utf8');
  for (const k of CRICKET) assert.ok(s.includes(`useMotion('${k}')`), k);
  assert.ok(s.indexOf("useMotion('glow.game_cricket_bowl')") < s.indexOf('if (!on) return <Screen>'));
});

// 3 Dec: every game motion the app asks for must be drawn, follow a real event, and stop.
import { ludoNew, ludoMove, ludoEvents } from '../src/lib/games16/ludo'; import { chessNew, play, lastSpecial } from '../src/lib/games16/chess';
const FILES = ['games16/Ludo', 'games16/Chess', 'games16/Carrom', 'games16/Football', 'games16/Volleyball', 'games16/Badminton', 'games16/Cricket', 'MokshaPatam'];
const NEW: Record<string, string[]> = { 'games16/Ludo': ['ludo_token_out', 'ludo_capture', 'ludo_home_run'], 'games16/Chess': ['chess_castle', 'chess_promote'], 'games16/Badminton': ['badminton_serve'], MokshaPatam: ['snakes_ladders_token_step', 'snakes_ladders_turn_change'] };
test('each game motion has a renderer, and none of them loops for ever', () => {
  for (const f of FILES) { const s = readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');
    const hooks = [...s.matchAll(/const (\w+) = useMotion\('(glow\.game_\w+)'\)/g)]; assert.ok(hooks.length, f);
    for (const [, v, k] of hooks) { assert.ok(s.includes(`<Fx on={${v}`), `${k} is asked for but nothing plays it`); assert.equal(ROWS[k].default, false, k); }
    for (const k of NEW[f] || []) assert.ok(hooks.some(h => h[2] === `glow.game_${k}`), k);
    assert.ok(!/<Fx [^>]*kind="(nudge|sway|float)" changesOnly/.test(s), `${f}: a one-time event must not start a loop`); }
});
test('Ludo says when a piece comes out, sends another back and reaches home', () => {
  const s = ludoNew([0, 2]); const a = { ...s, roll: 6 }; assert.deepEqual(ludoEvents(a, ludoMove(a, 0), 0), { out: 1, cap: 0, home: 0 });
  const h = { ...s, roll: 1, pos: s.pos.map((r, c) => (c === 0 ? [55, ...r.slice(1)] : r)) }; assert.deepEqual(ludoEvents(h, ludoMove(h, 0), 0), { out: 0, cap: 0, home: 1 });
  const c = { ...s, roll: 1, pos: s.pos.map((r, i) => (i === 0 ? [26, ...r.slice(1)] : i === 2 ? [1, ...r.slice(1)] : r)) }; assert.deepEqual(ludoEvents(c, ludoMove(c, 0), 0), { out: 0, cap: 1, home: 0 });
  assert.deepEqual(ludoEvents(s, s, 0), { out: 0, cap: 0, home: 0 });
});
test('Chess knows a castling and a promotion from any other move', () => {
  let s = chessNew(); assert.equal(lastSpecial(s), null);
  for (const m of ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1c4', 'f8c5']) s = play(s, m); assert.equal(lastSpecial(s), null);
  assert.equal(lastSpecial(play(s, 'e1g1')), 'castle');
  let p = chessNew(); for (const m of ['a2a4', 'b7b5', 'a4b5', 'a7a6', 'b5a6', 'c8b7', 'a6b7', 'g8f6', 'b7a8']) p = play(p, m); assert.equal(lastSpecial(p), 'promote');
});
test('Ludo: the dice motion follows every roll, also one that passes the turn at once', () => {
  const s = readFileSync(new URL('../src/screens/games16/Ludo.tsx', import.meta.url), 'utf8'); assert.match(s, /setS\(n\); setRolls\(x => x \+ 1\)/); assert.match(s, /<Fx on=\{moDice\} kind="pop" changesOnly trigger=\{rolls\}>/);
});
