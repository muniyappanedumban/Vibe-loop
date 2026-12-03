import { test } from 'node:test'; import assert from 'node:assert/strict'; import { existsSync, readFileSync } from 'node:fs';
import { rose } from '../src/lib/gameCues';
test('a sound plays when its number goes up, never when the screen opens or a new game starts', () => {
  assert.equal(rose(null, [['hit', 5]]), null); assert.equal(rose([5], [['hit', 5]]), null); assert.equal(rose([5], [['hit', 6]]), 'hit');
  assert.equal(rose([5], [['hit', 0]]), null); assert.equal(rose([1, 1], [['hit', 2], ['point', 2]]), 'point');
});
test('every sound file exists, and every kept game has sounds', () => {
  for (const c of ['move', 'hit', 'dice', 'point', 'out', 'win']) assert.ok(existsSync(new URL(`../assets/sounds/${c}.wav`, import.meta.url)), c);
  for (const f of ['MokshaPatam', ...['Ludo', 'Carrom', 'Chess', 'Football', 'Cricket', 'Badminton', 'Volleyball'].map(x => `games16/${x}`)]) assert.match(readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8'), /<GameSound (key=\{[^}]*\} )?cues=/, f);
});
