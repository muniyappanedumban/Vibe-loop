// R77/R79 Football shoot-out: the keeper is strong but beatable by skill; same shot, same result; shoot-out ends correctly.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { kick, keeper, take, shootoutNew, goals, type Zone } from '../src/lib/games16/football.ts';
const Z = (col: 0 | 1 | 2, row: 0 | 1 | 2): Zone => ({ col, row });
test('soft shots and the middle are saved; a hard low corner or a firm top corner scores', () => {
  assert.equal(kick(Z(0, 2), 0.4).result, 'saved'); assert.equal(kick(Z(1, 0), 0.9).result, 'saved');
  assert.equal(kick(Z(2, 2), 0.85).result, 'goal'); assert.equal(kick(Z(0, 0), 0.7).result, 'goal'); assert.deepEqual(kick(Z(0, 0), 0.7), kick(Z(0, 0), 0.7));
});
test('too much power: over the top or off the post', () => { assert.equal(kick(Z(1, 0), 0.95).result, 'over'); assert.equal(kick(Z(2, 2), 0.99).result, 'post'); });
test('there is always a way to score (no rigged keeper)', () => { let any = false; for (const c of [0, 2] as const) for (const r of [0, 1, 2] as const) for (let p = 0.5; p <= 0.96; p += 0.02) if (kick(Z(c, r), p).result === 'goal') any = true; assert.ok(any); assert.deepEqual(keeper(Z(2, 1), 0.3), Z(2, 1)); });
test('shoot-out ends early when one side cannot catch up, and goes to sudden death', () => {
  let s = shootoutNew(); const g = kick(Z(2, 2), 0.85), m = kick(Z(1, 1), 0.5);
  for (let i = 0; i < 3; i++) { s = take(s, g); s = take(s, m); } assert.equal(s.winner, 0); assert.equal(goals(s.kicks[0]), 3);
  let t = shootoutNew(); for (let i = 0; i < 5; i++) { t = take(t, g); t = take(t, g); } assert.equal(t.winner, null); t = take(t, g); t = take(t, m); assert.equal(t.winner, 0);
});
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Football screen: switch exactly true, no difficulty UI, registered', () => {
  const s = __RFS(new URL('../src/screens/games16/Football.tsx', import.meta.url), 'utf8'); assert.match(s, /game_football === true/); assert.ok(!/[Dd]ifficulty|Level \d|Easy|Medium/.test(s.replace(/^\/\/.*$/gm, '')));
  assert.match((__RFS(new URL('../src/screens/GamesHub.tsx', import.meta.url), 'utf8') + __RFS(new URL('../src/lib/gameRoutes.ts', import.meta.url), 'utf8')), /football: 'GameFootball'/);
  assert.match(s, /accessibilityLabel={`Shoot /);   // zones are real buttons (SVG onPress can miss clicks on the web)
});
