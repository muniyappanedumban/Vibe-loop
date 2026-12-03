import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ariaSort, counter, filterChips, filterRows, nextSort, sortRows } from '../src/tableSort.ts';
const r = (name: string, status: string, budget: number, spent = 0, impressions = 0, startAt = 0) => ({ name, status, budget, spent, impressions, startAt });
const rows = [r('beta', 'active', 300, 5, 10, 3), r('Alpha', 'paused', 100, 9, 30, 1), r('gamma', 'draft', 200, 1, 20, 2), r('alpha 2', 'approved', 100, 0, 0, 4)];
test('sorts by text without case, numbers by value, both ways', () => {
  assert.deepEqual(sortRows(rows, { key: 'name', dir: 'asc' }).map(x => x.name), ['Alpha', 'alpha 2', 'beta', 'gamma']);
  assert.deepEqual(sortRows(rows, { key: 'name', dir: 'desc' }).map(x => x.name), ['gamma', 'beta', 'alpha 2', 'Alpha']);
  assert.deepEqual(sortRows(rows, { key: 'impressions', dir: 'desc' }).map(x => x.impressions), [30, 20, 10, 0]);
  assert.deepEqual(sortRows(rows, { key: 'startAt', dir: 'asc' }).map(x => x.startAt), [1, 2, 3, 4]);
});
test('ties keep the server order; no sort keeps it too; input untouched', () => {
  assert.deepEqual(sortRows(rows, { key: 'budget', dir: 'asc' }).map(x => x.name), ['Alpha', 'alpha 2', 'gamma', 'beta']);
  assert.deepEqual(sortRows(rows, null), rows); assert.notEqual(sortRows(rows, null), rows);
  assert.equal(rows[0].name, 'beta');
});
test('missing numbers go last', () => {
  const xs = [r('a', 'x', NaN), r('b', 'x', 5), r('c', 'x', 1)];
  assert.deepEqual(sortRows(xs, { key: 'budget', dir: 'asc' }).map(x => x.name), ['c', 'b', 'a']);
  assert.deepEqual(sortRows(xs, { key: 'budget', dir: 'desc' }).map(x => x.name), ['b', 'c', 'a']);
});
test('click cycle and aria-sort', () => {
  let s = nextSort(null, 'spent'); assert.deepEqual(s, { key: 'spent', dir: 'asc' }); assert.equal(ariaSort(s, 'spent'), 'ascending'); assert.equal(ariaSort(s, 'name'), 'none');
  s = nextSort(s, 'spent'); assert.equal(ariaSort(s, 'spent'), 'descending');
  assert.equal(nextSort(s, 'spent'), null); assert.deepEqual(nextSort(s, 'name'), { key: 'name', dir: 'asc' });
});
test('status filter keeps the old tab rules; text filter by name', () => {
  assert.deepEqual(filterRows(rows, 'active', '').map(x => x.name), ['beta', 'alpha 2']);
  assert.equal(filterRows(rows, 'all', '').length, 4);
  assert.deepEqual(filterRows(rows, 'all', '  ALPHA ').map(x => x.name), ['Alpha', 'alpha 2']);
  assert.deepEqual(filterRows(rows, 'active', 'alpha').map(x => x.name), ['alpha 2']);
  assert.deepEqual(filterRows([r('x', 'rejected', 1)], 'draft', '').length, 1);
});
test('chips only for filters in use', () => {
  assert.deepEqual(filterChips('all', ' ', s => s), []);
  assert.deepEqual(filterChips('pending', 'tea', s => s === 'pending' ? 'in review' : s).map(c => c.label), ['Status: in review', 'Name contains “tea”']);
});
test('counter text and near-limit', () => {
  assert.deepEqual(counter(3, 80), { text: '3 / 80', near: false });
  assert.equal(counter(71, 80).near, false); assert.equal(counter(72, 80).near, true);
  assert.equal(counter(34, 40).near, false); assert.equal(counter(35, 40).near, true);
});
