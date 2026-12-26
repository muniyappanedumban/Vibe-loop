// One line for a page that could not read everything, one press for all of it, and nothing typed is thrown away (src/lostReads.ts, 26 Dec 2026).
import assert from 'node:assert/strict'; import { beforeEach, test } from 'node:test';
import { askLost, forgetLost, isLoss, lostCount, noteLost, onLost } from '../src/lostReads';

beforeEach(forgetLost);
test('only the connection and a fault of the server count; "not found", "no rights" and a 503 with its own words are answers', () => {
  assert.deepEqual([[0], [500], [502], [503, 'No key is set for this yet'], [404], [403], [200]].map(([s, d]) => isLoss(s as number, d)), [true, true, true, false, false, false, false]);
});
test('a read counts once, and no longer when it arrives; the frame is told only when something changed', () => {
  let told = 0; const stop = onLost(() => { told++; });
  noteLost('/admin/a', true); noteLost('/admin/a', true); assert.equal(lostCount(), 1); noteLost('/admin/b', false); noteLost('/admin/a', false); assert.equal(lostCount(), 0); assert.equal(told, 2);
  stop(); noteLost('/admin/a', true); assert.equal(told, 2);
});
test('the same address read by the page itself and by useApi are two reads: one that arrives does not hide the other', () => {
  noteLost('/admin/config/layers', true, true); noteLost('/admin/config/layers', true); noteLost('/admin/config/layers', false, true); assert.equal(lostCount(), 1);
});
test('"Try again" asks all reads at once and opens the page again only for reads that cannot ask by themselves', () => {
  let asked = 0, opened = 0; const ask = () => { asked++; }, open = () => { opened++; return true; };
  noteLost('/admin/a', true, true); askLost(ask, open); assert.deepEqual([asked, opened, lostCount()], [1, 0, 0]);
  noteLost('/admin/b', true); askLost(ask, open); assert.deepEqual([asked, opened, lostCount()], [2, 1, 0]);
});
test('something typed is kept: the page is not opened again and its line stays', () => {
  noteLost('/admin/a', true, true); noteLost('/admin/b', true); askLost(() => {}, () => false); assert.equal(lostCount(), 1);
});
