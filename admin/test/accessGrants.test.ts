import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EMPTY, creditProblem, grantBody, stateOf, type Grant } from '../src/accessGrants.ts';

test('R136: a grant sends only what its kind needs', () => {
  const f = { ...EMPTY, subjectId: ' u1 ', feature: 'hd_export', reason: 'support case 12' };
  assert.deepEqual(grantBody({ ...f, parts: 'x', priceCode: 'y' }, null, 1).body, { subject: 'user', subjectId: 'u1', feature: 'hd_export', mode: 'both', model: 'free', reason: 'support case 12', endAt: null });
  assert.ok(grantBody({ ...f, model: 'partial' }, null, 1).problem && grantBody({ ...f, model: 'paid' }, null, 1).problem && grantBody(f, 1, 1).problem && grantBody({ ...f, reason: 'x' }, null, 1).problem);
});

test('R136: what a grant is now; credits are whole numbers', () => {
  const g = { startAt: 10, endAt: 20, revokedAt: null } as Grant;
  assert.deepEqual([stateOf(g, 5), stateOf(g, 15), stateOf(g, 20), stateOf({ ...g, revokedAt: 12 }, 15)], ['not started', 'active', 'expired', 'ended']);
  const c = { uid: 'u1', kind: 'credit' as const, amount: '50', reason: 'late refund' };
  assert.equal(creditProblem(c), null); for (const amount of ['0', '-5', '1.5', '']) assert.notEqual(creditProblem({ ...c, amount }), null);
});

test('W 52: a number of times goes only with a free gift of something that is counted', () => {
  const f = { ...EMPTY, subjectId: 'u1', feature: 'hd_export', reason: 'support case 12', uses: '3' };
  assert.equal((grantBody(f, null, 1).body as any).uses, 3); assert.ok(grantBody({ ...f, uses: '0' }, null, 1).problem && grantBody({ ...f, uses: '1.5' }, null, 1).problem);
  for (const x of [{ ...f, model: 'denied' }, { ...f, feature: 'live' }, { ...f, uses: '' }]) assert.equal((grantBody(x, null, 1).body as any).uses, undefined);
});
