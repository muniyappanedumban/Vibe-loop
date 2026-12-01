import { test } from 'node:test';
import assert from 'node:assert/strict';
import { afterAnswer, cleanIdentifier, isCode } from '../src/signinFlow.ts';
test('a token signs in; a 2-step ticket asks for the 2-step code; anything else says to finish in the app', () => {
  assert.deepEqual(afterAnswer({ token: 't' }), { token: 't', refreshToken: null });
  assert.deepEqual(afterAnswer({ token: 't', refreshToken: 'r' }), { token: 't', refreshToken: 'r' });      // kept for the silent refresh
  assert.deepEqual(afterAnswer({ mfaRequired: true, mfaTicket: 'k' }), { step: { kind: 'mfa', ticket: 'k' } });
  assert.ok('error' in afterAnswer({}));
  assert.ok('error' in afterAnswer({ mfaRequired: true }));      // a ticket is needed to go on
});
test('identifier and code checks', () => {
  assert.equal(cleanIdentifier('  @riya '), '@riya');
  assert.equal(isCode('123456'), true); assert.equal(isCode(' 123456 '), true);
  for (const c of ['12345', '1234567', 'abcdef', '']) assert.equal(isCode(c), false);
});
