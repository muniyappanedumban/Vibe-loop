// R75 showcase Moksha Patam: board geometry, hops, drawn art, switch and Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { cellXY, hopPath, snakePath, ladder } from '../src/lib/games5/mokshaGeo.ts';
import { JUMPS, slFrom } from '../src/lib/games5/snakeLadder.ts';
test('squares snake from bottom-left to top-left', () => {
  assert.deepEqual(cellXY(1, 100), { x: 5, y: 95 }); assert.deepEqual(cellXY(10, 100), { x: 95, y: 95 }); assert.deepEqual(cellXY(11, 100), { x: 95, y: 85 }); assert.deepEqual(cellXY(100, 100), { x: 5, y: 5 });
});
test('hops pass each square; past 100 stays', () => { assert.deepEqual(hopPath(0, 3), [1, 2, 3]); assert.deepEqual(hopPath(97, 5), []); assert.deepEqual(hopPath(96, 4), [97, 98, 99, 100]); });
test('art helpers are well formed', () => { assert.match(snakePath({ x: 0, y: 0 }, { x: 50, y: 80 }, 10), /^M0\.0,0\.0 C/); const L = ladder({ x: 0, y: 100 }, { x: 0, y: 0 }, 10); assert.equal(L.rails.length, 2); assert.ok(L.rungs.length >= 1); });
test('screen: switch exactly true, real name, reduce motion, own drawn art', () => {
  const s = __RFS(new URL('../src/screens/MokshaPatam.tsx', import.meta.url), 'utf8');
  assert.match(s, /game_snakeladder === true/); assert.match(s, /if \(rm\) \{ setDie\(r\); finish\(\); return; \}/); assert.match(s, /accounts\.find/); assert.match(s, /from 'react-native-svg'/);
  assert.ok(!/https?:\/\//.test(s), 'no downloaded art');
  assert.match(__RFS(new URL('../src/screens/Games5.tsx', import.meta.url), 'utf8'), /export \{ GameSnakes \} from '\.\/MokshaPatam'/);
});
import { isDark } from '../src/lib/games5/mokshaGeo.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('checkerboard: neighbours across and above differ', () => { for (let n = 1; n < 100; n++) { const { x, y } = cellXY(n, 100); for (let m = 1; m <= 100; m++) { const p = cellXY(m, 100); if (Math.abs(p.x - x) + Math.abs(p.y - y) === 10) assert.notEqual(isDark(n), isDark(m), `${n}/${m}`); } } });

test('a game between phones: the server places, turn, last roll and winner on this board', () => {
  const v = { players: ['asha', 'ravi'], pos: { asha: 25, ravi: 0 }, turn: 'ravi', log: [{ by: 'asha', roll: 4, from: 0, to: 25 }] };
  assert.deepEqual(slFrom(v), { pos: [25, 0], turn: 1, winner: null, last: { roll: 4, from: 0, to: 25 } });
  assert.equal(slFrom({ ...v, turn: null, result: { winner: 'asha' } }).winner, 0);
  const py = readFileSync(new URL('../../backend/app/game_rules/mokshapatam.py', import.meta.url), 'utf8').match(/JUMPS = \{([^}]*)\}/)![1];
  assert.deepEqual(Object.fromEntries(py.split(',').map(x => x.split(':').map(Number))), JUMPS, 'the same snakes and ladders on both sides');
});
