import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { newer } from '../src/lib/configFresh';
test('reload only for a newer, valid version', () => {
  assert.equal(newer('8', 7), true); assert.equal(newer('7', 7), false); assert.equal(newer('6', 7), false);
  assert.equal(newer(null, 7), false); assert.equal(newer('x', 0), false); assert.equal(newer('3', null), true);
});
test('every API answer is checked', () => { assert.match(readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8'), /noteConfigVersion\(r\.headers\.get\('x-config-version'\), path\)/); });
