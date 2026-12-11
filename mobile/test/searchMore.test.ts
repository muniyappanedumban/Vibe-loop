// R187: "Show more" in SearchAll (features.searchPaging, OFF): the next page of one kind, a shown result never shown twice.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
test('show more only with searchPaging exactly true', () => { assert.match(s, /searchPaging === true/); assert.match(s, /\(extra\[c\] \? extra\[c\]\.more : d!\.more\?\.\[c\]\)/); });
test('asks one kind with the next page', () => { assert.match(s, /&cats=\$\{c\}&limit=5&page=\$\{page\}/); });
test('drops a result already shown', () => { assert.match(s, /!had\.has\(i\.id\)/); });
test('no Show more past the last page the server answers (page 9)', () => {
  assert.match(s, /const LAST_PAGE = 9;/);
  assert.match(s, /if \(page > LAST_PAGE\) return;/);
  assert.match(s, /paging && \(extra\[c\]\?\.page \?\? 0\) < LAST_PAGE && /);
});
test('a late page answer for an earlier search is dropped', () => {
  assert.match(s, /const asked = d\.q;/);
  assert.match(s, /shownQ\.current === asked && setExtra\(/);
  assert.match(s, /shownQ\.current = d\?\.q \?\? '';/);
});
