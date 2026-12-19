import { test } from 'node:test';
import assert from 'node:assert/strict';
import { matches, findWords } from '../src/adminFind.ts';

test('admin search drops action words', () => { assert.equal(matches('disable Flicks', 'Flicks switch'), true); assert.deepEqual(findWords('turn off'), []); });
test('admin search knows plain synonyms', () => { assert.equal(matches('money', 'Finance home'), true); assert.equal(matches('driver suspension', 'Rider ban rules'), true); });
test('admin search forgives one wrong letter', () => { assert.equal(matches('refnd', 'Refund policy'), true); assert.equal(matches('maintenence', 'Maintenance mode'), true); });
test('admin search does not match unrelated text', () => { assert.equal(matches('payouts', 'Sticker packs'), false); assert.equal(matches('', 'x'), false); });

import { searches, noteSearch, saveSearch, clearSearches } from '../src/adminFind.ts';
test('recent and saved admin searches: newest first, no repeats, at most 8, cleared together', () => {
  const m = new Map<string, string>(); const s = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) };
  for (let i = 0; i < 10; i++) noteSearch(s, 'q' + i); noteSearch(s, 'q5'); saveSearch(s, 'refunds');
  assert.deepEqual(searches(s).recent.slice(0, 2), ['q5', 'q9']); assert.equal(searches(s).recent.length, 8); assert.deepEqual(searches(s).saved, ['refunds']);
  clearSearches(s); assert.deepEqual(searches(s), { recent: [], saved: [] });
});
