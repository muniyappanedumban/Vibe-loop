import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { quietKeyboard } from '../src/lib/quietKeyboard.ts';
test('only in a vault chat, only with the switch on; every other chat keeps its keyboard', () => {
  assert.equal(quietKeyboard(true, true).autoCorrect, false); for (const [a, b] of [[true, false], [false, true], [false, false]] as const) assert.deepEqual(quietKeyboard(a, b), {});
  const s = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); assert.match(s, /quietKeyboard\(useConfig\(x => \(x\.cfg\.features as any\)\.quietKeyboard === true\), vaultHere\.includes\(c\?\.id \?\? ''\)\)/); assert.match(s, /<TextInput \{\.\.\.quietKeys\} value=\{toBox\(txt\)\}/);
});
