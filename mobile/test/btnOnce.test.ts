import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('Btn: one tap = one action; a press still working ignores more taps (owner 22 Dec, simple)', () => {
  const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
  assert.match(s, /busy\.current = now \+ 250;/); assert.match(s, /busy\.current = Infinity; r\.then\(/);
  assert.match(s, /const tap = once && kind !== 'ghost' \? \(\) => \{ buzz\(\); once\(\); \} : once;/);
});
