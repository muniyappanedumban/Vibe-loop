// The generated R72 stylesheet (scripts/gen-motions.mjs → src/motion/motions.css) must be able to run: every animation it names has
// a @keyframes, no selector list is cut inside :is(…), and a screen whose own element is the card (SignIn) is matched too.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const css = readFileSync(new URL('../src/motion/motions.css', import.meta.url), 'utf8');

test('every animation the motions use is defined (130 used a name that did not exist)', () => {
  const defined = new Set([...css.matchAll(/@keyframes ([\w-]+)/g)].map(m => m[1]));
  const used = new Set([...css.matchAll(/animation:([\w-]+)/g)].map(m => m[1]));
  assert.deepEqual([...used].filter(n => !defined.has(n)), []);
});

test('no motion class is pasted inside an :is() list (the old comma split did that)', () => {
  assert.equal(/:is\([^)]*html\.mo-/.test(css), false);
});

test('the sign-in card rise also matches the screen element itself (data-mscreen sits on the card form)', () => {
  assert.match(css, /html\.mo-ads-r72-ads-manager-web-sign-in-card-rise \[data-mscreen="SignIn"\]:is\(\.auth__card\)/);
});
