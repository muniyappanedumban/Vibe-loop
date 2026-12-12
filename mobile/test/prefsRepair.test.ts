import { test } from 'node:test';
import assert from 'node:assert/strict';
import { repairPrefs, isStrList, oneOf } from '../src/lib/prefsRepair';

const cur = { q: '1080p', order: [] as string[], set: () => {} };
const checks = { q: oneOf(['720p', '1080p', 'original']), order: isStrList };
test('a good saved value is kept', () => assert.deepEqual(repairPrefs({ q: '720p', order: ['a'] }, cur, checks).q, '720p'));
test('a value that no longer fits falls back to the default, only for that field', () => {
  const r = repairPrefs({ q: '4k', order: ['a', 'b'] }, cur, checks); assert.equal(r.q, '1080p'); assert.deepEqual(r.order, ['a', 'b']);
});
test('broken storage gives the defaults, functions kept, unknown fields dropped', () => {
  assert.equal(repairPrefs('junk', cur, checks), cur);
  const r = repairPrefs({ q: '720p', evil: 1, order: [1] }, cur, checks) as any; assert.equal(r.evil, undefined); assert.deepEqual(r.order, []); assert.equal(typeof r.set, 'function');
});
