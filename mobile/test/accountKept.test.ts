import test from 'node:test';
import assert from 'node:assert/strict';
import { accessLine } from '../src/lib/myAccess.ts';
test('a part that is switched off for now says that what the person has stays theirs, with the date', () => {
  const i = { feature: 'x', allowed: false, layer: 2 as const, why: 'switch_off' as const };
  assert.equal(accessLine({ ...i, kept: true, endsAt: Date.UTC(2027, 2, 31) }).words, 'Switched off for now. It stays yours until 31 Mar 2027.');
  assert.equal(accessLine({ ...i, kept: true, endsAt: null }).words, 'Switched off for now. It stays yours.');
  assert.equal(accessLine(i).words, 'Not available on your account');
});

test('a gift with a number says how many are left', () => {
  assert.equal(accessLine({ feature: 'hd_export', allowed: true, layer: 3, why: 'granted', left: 2 } as any).words, 'Free until LoopVib ends it (LoopVib gift). 2 left to use.');
});
