// R187 §3: the search screen keeps recent searches on the device (never a private one), suggests while typing, and can retry.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { withRecent, readRecent, MAX_RECENT } from '../src/lib/recentSearchList';
const s = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
const store = readFileSync(new URL('../src/lib/recentSearches.ts', import.meta.url), 'utf8');

test('newest first, each search once (case aside), at most ten', () => {
  assert.deepEqual(withRecent(['chai', 'Pune'], 'pune'), ['pune', 'chai']);
  assert.deepEqual(withRecent([], '  '), []);
  const many = Array.from({ length: 15 }, (_, i) => `q${i}`).reduce((l, x) => withRecent(l, x), [] as string[]);
  assert.equal(many.length, MAX_RECENT); assert.equal(many[0], 'q14');
});
test('a damaged saved list reads as empty, and only text is kept', () => {
  assert.deepEqual(readRecent('{bad'), []); assert.deepEqual(readRecent(null), []);
  assert.deepEqual(readRecent(JSON.stringify(['a', 3, '', 'b'])), ['a', 'b']);
});
test('a private search is never kept; a search is kept on submit and when a result is opened', () => {
  assert.match(s, /const remember = \(text: string\) => \{ if \(priv \|\| !text\.trim\(\)\) return;/);
  assert.match(s, /onSubmitEditing=\{\(\) => remember\(q\)\}/);
  assert.match(s, /\{ remember\(q\); navigation\.navigate\(to\.name, to\.params\); \}/);
});
test('per account, and an account leaving the device takes its list', () => {
  assert.match(store, /vl\.search\.recent\.\$\{account \|\| '-'\}/); assert.match(store, /onForgetAccount\(id => \{ clearRecent\(id\); \}\)/);
  assert.match(s, /setMine\(\[\]\); clearRecent\(account\);/);
});
test('suggestions while typing, a late answer for an older query dropped', () => {
  assert.match(s, /\/search\/suggest\?q=\$\{encodeURIComponent\(k\)\}/); assert.match(s, /if \(live\) setSugg\(/);
});
test('an error offers Try again, and offline says so', () => {
  assert.match(s, /setTries\(n => n \+ 1\)/); assert.match(s, /\[q, priv, on, tries(, tab)?(, author)?(, bySort)?\]/);
  assert.match(s, /q\.trim\(\) && !online\(\)/);
});
test('a private search asks no suggestions (nothing typed is sent for them)', () => {
  assert.match(s, /if \(!on \|\| !k \|\| priv \|\| !online\(\)\) \{ setSugg\(\[\]\); return; \}/);
  assert.match(s, /\}, \[q, on, priv\]\);/);
});
