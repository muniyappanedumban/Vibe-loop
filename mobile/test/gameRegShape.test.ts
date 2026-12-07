// vibeloop9 J1 (2 Dec): the Games screen crashed when R77 registry rows had no `modes` and an object `rules`.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { regModes, regRules } from '../src/lib/gameRegShape';
const r77 = { id: 'mokshapatam', name: 'Moksha Patam', min: 1, max: 4, minutes: 15, rules: { setup: 'Everyone starts off the board.', turn: ['Roll and move.', 'A 6 rolls again.'] } };
test('a row with no modes and object rules reads safely', () => {
  assert.deepEqual(regModes(r77), []);
  assert.deepEqual(regRules(r77), ['Everyone starts off the board.', 'Roll and move.', 'A 6 rolls again.']);
});
test('normal rows are unchanged; junk is dropped, never thrown', () => {
  assert.deepEqual(regModes({ modes: ['solo', 'friends'] }), ['solo', 'friends']);
  assert.deepEqual(regRules({ rules: ['a', 'b'] }), ['a', 'b']);
  for (const bad of [undefined, null, 5, { modes: 'x', rules: 7 }, { modes: [1, 'solo'], rules: [null, 'ok'] }]) { assert.doesNotThrow(() => { regModes(bad as any); regRules(bad as any); }); }
  assert.deepEqual(regModes({ modes: [1, 'solo'] }), ['solo']); assert.deepEqual(regRules({ rules: [null, 'ok'] }), ['ok']); assert.deepEqual(regRules({ rules: 'one line' }), ['one line']);
});
test('GamesHub reads modes and rules only through the guards', () => {
  const s = readFileSync(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /g\.modes\.|g\.rules\./); assert.match(s, /regModes\(g\)/); assert.match(s, /regRules\(g\)/);
});
