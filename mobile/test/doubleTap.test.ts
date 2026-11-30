import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isDoubleTap, doubleTapReacts, DOUBLE_TAP_MS } from '../src/lib/doubleTap';
test('ONE LIST 1068: two taps inside the window are a double tap; the first tap never is', () => {
  assert.equal(isDoubleTap(1000, 0), false); assert.equal(isDoubleTap(1200, 1000), true); assert.equal(isDoubleTap(1000 + DOUBLE_TAP_MS, 1000), false);
});
test('a double tap adds a heart only when there is no reaction yet (never removes or replaces one)', () => {
  assert.equal(doubleTapReacts(undefined), true); assert.equal(doubleTapReacts('heart'), false); assert.equal(doubleTapReacts('fire'), false);
});
test('PostCard uses the rule', () => {
  const s = readFileSync('src/screens/Social.tsx', 'utf8');
  assert.match(s, /if \(isDoubleTap\(n, lastTap\.current\)\)/); assert.match(s, /if \(doubleTapReacts\(st\.myReacts\[p\.id\]\)\) st\.react\(p\.id, 'heart'\)/);
});
