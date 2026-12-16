import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { tap } from '../src/lib/quickHideRules.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
test('three quick taps hide, slow ones do not', () => {
  let r = tap([], 0); r = tap(r.times, 400); assert.equal(r.hide, false); r = tap(r.times, 900); assert.deepEqual(r, { times: [], hide: true });
  let q = tap([], 0); q = tap(q.times, 1400); q = tap(q.times, 2800); assert.equal(q.hide, false);
});
test('needs the switch and the person, and touches still go through', () => {
  const s = src('src/lib/quickHide.tsx'); assert.match(s, /if \(!on \|\| !mine \|\|/); assert.match(s, /onTouchStart=/); assert.doesNotMatch(s, /onStartShouldSetResponder/); assert.match(src('App.tsx'), /<QuickHideCover \/><AppLockOverlay \/>/);
});
test('choices under a post and the sponsor of a Hood follow their switches', () => {
  assert.match(src('src/components/PostPaths.tsx'), /on && Array\.isArray\(post\?\.paths\)/); assert.match(src('src/chat/HoodSponsor.tsx'), /if \(!on \|\| !d\) return null/);
});
