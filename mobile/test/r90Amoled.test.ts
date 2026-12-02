// R90: AMOLED (pure black) appearance. OFF by default: the choice shows only with features.amoledTheme === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const rd = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('black mode is a dark mode with a true-black background', () => {
  const s = rd('src/theme/appearance.ts');
  assert.match(s, /m === 'dark' \|\| m === 'black' \|\|/);
  assert.match(s, /bg: '#000000'/); assert.match(s, /if \(m === 'black'\) \{ Object\.assign\(C, AMOLED\.C\)/);
  assert.match(s, /v === 'black'\) current = v/);
});
test('the Black option is behind amoledTheme === true and falls back to Dark when switched off', () => {
  const s = rd('src/screens/Extras.tsx');
  assert.match(s, /amoledTheme === true/); assert.match(s, /\.\.\.\(blackOn \? \[\{ key: 'black'/); assert.match(s, /blackOn \|\| m !== 'black' \? m : 'dark'/);
});
