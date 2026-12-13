import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('the Look picker shows only behind adworks.looks, never on the sign-in page', () => {
  const src = readFileSync(new URL('../src/pages.tsx', import.meta.url), 'utf8');
  const all = src.match(/<LookPicker \/>/g) ?? [];
  const gated = src.match(/looks && <LookPicker \/>/g) ?? [];
  assert.ok(all.length > 0); assert.equal(all.length, gated.length);
});
