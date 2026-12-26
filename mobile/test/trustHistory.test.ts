import { test } from 'node:test'; import assert from 'node:assert/strict';
import { againDocs, decided } from '../src/lib/trust';

test('decisions newest first; only refused or unable may be sent again', () => {
  const c = (id: string, status: string, at: number, decidedAt: number | null) => ({ id, kind: 'realmark', scope: 'both', docs: [], status, reason: null, at, decidedAt });
  const r = decided([c('a', 'approved', 1, 5), c('b', 'in_review', 9, null), c('c', 'refused', 2, 8), c('d', 'withdrawn', 3, 4), c('e', 'unable', 1, 6)]);
  assert.deepEqual(r.map(x => [x.id, x.again]), [['c', true], ['e', true], ['a', false], ['d', false]]);
});
test('documents sent again: still usable only', () => {
  const d = (id: string, status: string) => ({ id, kind: 'pan', status } as any);
  assert.deepEqual(againDocs(['1', '2', '3'], [d('1', 'accepted'), d('2', 'reupload'), d('3', 'added'), d('4', 'added')]), ['1', '3']);
  assert.deepEqual(againDocs(undefined, [d('1', 'accepted')]), []);
});
