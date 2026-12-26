import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cellLabels, noRows } from '../src/tableCards.ts';

test('each cell takes its column name', () => {
  assert.deepEqual(cellLabels(['Person', ' Amount ', 'State'], 3), ['Person', 'Amount', 'State']);
});
test('an unnamed column (actions) gets no label', () => {
  assert.deepEqual(cellLabels(['Person', ''], 2), ['Person', null]);
});
test('a row that does not match the header gets no labels', () => {
  assert.deepEqual(cellLabels(['A', 'B', 'C'], 1), [null]);
});

test('a table with a heading and no line below it says so; one with lines, or without a heading, is left alone', () => {
  assert.equal(noRows(3, 0), true); assert.equal(noRows(3, 1), false); assert.equal(noRows(0, 0), false);
});
