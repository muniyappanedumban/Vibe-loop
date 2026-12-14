import test from 'node:test';
import assert from 'node:assert/strict';
import { CATALOG_GROUPS, catalogGroupOf } from '../src/catalogGroups.ts';

test('every catalogue module 1..100 is in exactly one group', () => {
  const all = CATALOG_GROUPS.flatMap(g => g[1]);
  assert.equal(all.length, 100); assert.deepEqual([...new Set(all)].sort((a, b) => a - b), Array.from({ length: 100 }, (_, i) => i + 1));
  assert.equal(catalogGroupOf('M041'), 'Money'); assert.equal(catalogGroupOf('M100'), 'Notifications and focus'); assert.equal(catalogGroupOf('x'), '');
});
