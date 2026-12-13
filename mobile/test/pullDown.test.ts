import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
// the rules only: the file itself needs react-native
const src = readFileSync(new URL('../src/lib/pullDown.ts', import.meta.url), 'utf8');
const rule = (name: string) => new Function('a', 'b', `const ${src.match(new RegExp(`export const (${name} = .*);`))![1].replace(/: number/g, '')}; return ${name}(a, b);`) as (a: number, b: number) => boolean;
test('swipe down: a clear downward pull only; a sideways move or a small slip does nothing', () => {
  const start = rule('isPullDown'), closes = rule('closes');
  assert.ok(start(3, 30)); assert.ok(!start(40, 30)); assert.ok(!start(0, 8)); assert.ok(!start(0, -60));
  assert.ok(closes(130, 0)); assert.ok(closes(60, 1)); assert.ok(!closes(60, 0.2));
});
