import { test } from 'node:test'; import assert from 'node:assert/strict';
import { inviteResult } from '../src/formInvites.ts';
test('the owner is told how many were invited and why others were not', () => {
  assert.equal(inviteResult({ queued: 3, skipped: { duplicate: 1, no_consent: 2, full: 0 } }), '3 invited · 1 already invited · 2 didn’t agree to be contacted');
  assert.equal(inviteResult({ queued: 0, skipped: {} }), '0 invited');
});
