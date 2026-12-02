import { test } from 'node:test';
import assert from 'node:assert/strict';
import { differing, matrix, scopes } from '../src/controlMatrix.ts';

const L = { base: { features: { a: true } }, 'zone:TN': { features: { a: false, b: true } }, 'lang:ta': { features: { a: false } }, 'country:IN': {} };

test('R135 §10: scopes are base first, then every non-language layer', () => {
  assert.deepEqual(scopes(L), ['base', 'country:IN', 'zone:TN']);
});

test('R135 §10: each cell is what that scope itself says; effective is base over the code default', () => {
  const rows = matrix(L, 'features', ['a', 'b', 'c'], k => k === 'c');
  assert.deepEqual(rows.map(r => [r.key, r.cells, r.effective, r.overridden]), [['a', ['on', '', 'off'], true, 1], ['b', ['', '', 'on'], false, 1], ['c', ['', '', ''], true, 0]]);
  assert.deepEqual(differing(rows).map(r => r.key), ['a', 'b']);
});
