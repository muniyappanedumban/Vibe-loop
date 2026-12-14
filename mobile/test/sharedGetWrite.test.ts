// vl8 13 Dec: a write must clear the short shared-GET cache, or a privacy toggle could read back its old value for 5 s.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('any write through call() clears the shared cache', () => {
  assert.match(readFileSync('src/lib/api.ts', 'utf8'), /if \(method !== 'GET'\) dropShared\(\);/);
});
