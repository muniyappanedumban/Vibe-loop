import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EMPTY, scopeBody } from '../src/staffScope.ts';

test('R136: scope body; read-only or draft-only never approves; checks before sending', () => {
  const now = 1000;
  const r = scopeBody({ ...EMPTY, modules: ['glow'], readOnly: true, canApprove: true }, 'tn, ka tn', 'c1 c2', 'audit week', now).body as Record<string, unknown>;
  assert.deepEqual(r.zones, ['TN', 'KA']); assert.deepEqual(r.campaignIds, ['c1', 'c2']); assert.equal(r.canApprove, false);
  assert.equal((scopeBody({ ...EMPTY, canApprove: true }, '', '', 'approver', now).body as Record<string, unknown>).canApprove, true);
  assert.equal((scopeBody(EMPTY, '', '', 'no change', now).body as Record<string, unknown>).moneyVisible, null);   // unset = as today
  assert.notEqual(scopeBody(EMPTY, '', '', 'x', now).problem, undefined);
  assert.notEqual(scopeBody({ ...EMPTY, endsAt: 999 }, '', '', 'ending', now).problem, undefined);
  assert.notEqual(scopeBody({ ...EMPTY, modules: ['ads'] }, '', '', 'module', now).problem, undefined);
});
