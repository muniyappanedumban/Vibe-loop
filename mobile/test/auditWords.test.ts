import { test } from 'node:test'; import assert from 'node:assert/strict'; import { auditWords } from '../src/lib/auditWords.ts';
test('account actions are shown in words, never as code names', () => {
  assert.equal(auditWords('auth.otp_login'), 'Signed in with a code'); assert.equal(auditWords('speakup.own_refused'), 'Own refused');
  assert.equal(auditWords('Order placed'), 'Order placed');
});
import { niceDay } from '../src/lib/niceDay.ts';
test('day keys are shown as dates', () => {
  assert.equal(niceDay('2026-12-12'), '12 Dec 2026'); assert.equal(niceDay('2026-12-12', false), '12 Dec'); assert.equal(niceDay('2026-12'), 'Dec 2026'); assert.equal(niceDay('12-13'), '13 Dec'); assert.equal(niceDay('2026-W50'), '2026-W50');
});
