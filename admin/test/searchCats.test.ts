import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FIRST_MOST, SAY, finds, inOrder, moved, scoreOf, withFirst, withOff, withWords, wrong, type CatRow, type CatRule } from '../src/searchCats.ts';
const row = (id: string, parts: Partial<CatRow['parts']>, x: Partial<CatRow> = {}): CatRow => ({ id, where: 'shop', name: id, n: 1, week: 0, before: 0, sold: 0, rated: 0, stars: null, searched: 0, searchedBefore: 0, parts: { popular: 0, trending: 0, searched: 0, rating: 0, fresh: 0, ...parts }, score: 0, first: false, off: false, extra: [], ...x });
const R: CatRule = { v: 1, weights: { popular: 4, trending: 3, searched: 2, rating: 2, fresh: 1 }, least: 1, off: [], first: [], words: {} };
test('the order on the page is the order the server will count', () => {
  const py = readFileSync(new URL('../../backend/app/search_categories.py', import.meta.url), 'utf8'); assert.match(py, /PARTS = \("popular", "trending", "searched", "rating", "fresh"\); WEIGHTS = \{"popular": 4, "trending": 3, "searched": 2, "rating": 2, "fresh": 1\}/); assert.match(py, new RegExp(`SHOW = ${FIRST_MOST};`)); assert.equal(SAY.length, 5);
  const a = row('a', { popular: 100 }), b = row('b', { trending: 100, rating: 100 }); assert.equal(scoreOf(a, R.weights), 33); assert.equal(scoreOf(b, R.weights), 42); assert.deepEqual(inOrder([a, b], R).map(c => c.id), ['b', 'a']); assert.deepEqual(inOrder([a, b], { ...R, weights: { ...R.weights, popular: 10 } }).map(c => c.id), ['a', 'b']); assert.deepEqual(inOrder([a, b], { ...R, first: ['a'] }).map(c => c.id), ['a', 'b']);
});
test('first and hidden exclude each other; up and down stay inside the list', () => {
  let r = withFirst(withFirst(R, 'a'), 'b'); assert.deepEqual(r.first, ['a', 'b']); assert.deepEqual(moved(r, 'b', -1).first, ['b', 'a']); assert.equal(moved(r, 'a', -1), r); r = withOff(r, 'a'); assert.deepEqual([r.first, r.off], [['b'], ['a']]); assert.deepEqual(withFirst(r, 'a').off, []);
  const full = { ...R, first: Array.from({ length: FIRST_MOST }, (_, i) => `x${i}`) }; assert.equal(withFirst(full, 'z'), full);
});
test('more words, finding, and what stops saving', () => {
  assert.deepEqual(withWords(R, 'a', ' boots, , trainers ').words, { a: ['boots', 'trainers'] }); assert.deepEqual(withWords({ ...R, words: { a: ['x'] } }, 'a', ' ').words, {}); assert.ok(finds(row('Shoes', {}, { of: 'Fashion' }), 'fash sho', 'shop')); assert.ok(!finds(row('Shoes', {}), '', 'job'));
  assert.equal(wrong(R), ''); assert.ok(wrong({ ...R, weights: { ...R.weights, popular: 11 } })); assert.ok(wrong({ ...R, weights: { popular: 0, trending: 0, searched: 0, rating: 0, fresh: 0 } })); assert.ok(wrong({ ...R, least: -1 }));
});
test('it is a card of Feed and Search, not a page of its own', () => { assert.match(readFileSync(new URL('../src/pages/FeedSearch.tsx', import.meta.url), 'utf8'), /module === 'glow' \? <SearchCategories \/> : null/); });
