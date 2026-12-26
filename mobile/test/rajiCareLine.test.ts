import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8');

test('every page where RAJI answers or writes says that it can be wrong, only in the new look', () => {
  for (const f of ['RjiAi', 'RajiAsk', 'RajiTalk', 'RjiCreate', 'RjiMore']) assert.match(src(f), /<Care \/>/, f);
  assert.match(src('rjiKit'), /export function Care\(\) \{\n  if \(!useSwitch\('loopLook'\)\) return null;/);
});
