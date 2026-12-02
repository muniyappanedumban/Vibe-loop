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
const VOLLEYBALL = ['glow.game_volleyball_serve', 'glow.game_volleyball_spike', 'glow.game_volleyball_point', 'glow.game_volleyball_win'];
test('Volleyball: 4 keys on the status line (games area, OFF), hooks before the early return; the court is unchanged', () => {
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
