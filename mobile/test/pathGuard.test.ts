import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { badPath } from '../src/lib/pathGuard.ts';

test('an address built from a missing id is caught', () => {
  for (const p of ['/shop/orders/', '/shop/orders/undefined', '/x/null/bill', '/a//b', '/posts/NaN']) assert.equal(badPath(p), true, p);
});
test('normal addresses pass, with or without a query', () => {
  for (const p of ['/', '/shop/orders', '/shop/orders/o_12', '/feed?after=10', '/users/u1/voice-intro']) assert.equal(badPath(p), false, p);
});
test('call() uses the guard before anything is sent', () => {
  const s = readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  assert.match(s, /export function call<[^\n]*\n\s+if \(badPath\(path\)\)/);
});
