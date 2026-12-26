import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { PART, partsOf } from '../src/lib/parts';
test('every line of a long list once, in its order, in parts of 40', () => {
  const all = Array.from({ length: 95 }, (_, i) => i); const p = partsOf(all);
  assert.deepEqual(p.map(x => x.length), [40, 40, 15]); assert.deepEqual(p.flat(), all); assert.deepEqual(partsOf([]), []); assert.equal(partsOf(all.slice(0, PART)).length, 1);
});
test('the lists of friends and chats, which have no end, are drawn in parts', () => {
  const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  for (const [f, was] of [['chat/screens/PeopleSimple.tsx', /\.friends\]\.sort\([^\n]*\)\.map\(p => <CRow/], ['chat/PeopleFinder.tsx', /list\.known\.map\(row\)/]] as const) { assert.match(src(f), /<Steps items=\{/, f); assert.doesNotMatch(src(f), was, f); }
});
