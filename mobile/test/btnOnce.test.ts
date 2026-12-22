import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('Btn: one tap = one action; a press still working ignores more taps (owner 22 Dec, simple)', () => {
  const s = readFileSync(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.match(s, /busy\.current = now \+ 250;/); assert.match(s, /busy\.current = Infinity; r\.then\(/);
  assert.match(s, /const tap = once && kind !== 'ghost' \? \(\) => \{ buzz\(\); once\(\); \} : once;/);
});
