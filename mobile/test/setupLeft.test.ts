// The "Finish setting up" card stands on the profile from the first picture, or waits for the next visit: it never pushes an open page down.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { leftOf, shownNext } from '../src/lib/setupRule';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
test('a card comes only when the page is opened, and goes at once', () => {
  assert.equal(shownNext(false, true, false), false); assert.equal(shownNext(false, true, true), true);
  assert.equal(shownNext(true, true, false), true); assert.equal(shownNext(true, false, false), false);
});
test('how far along', () => {
  assert.deepEqual(leftOf('u', { done: false, step: 'b', steps: ['a', 'b', 'c', 'd'] }), { id: 'u', need: true, pct: 25 });
  assert.deepEqual(leftOf('u', { done: true, step: 'done', steps: ['a'] }), { id: 'u', need: false, pct: null });
});
test('Home asks before the profile is opened', () => { assert.match(src('screens/Social.tsx'), /void askSetup\(\)/); assert.match(src('screens/GetStarted.tsx'), /if \(!shown \|\| !need\) return null/); });
