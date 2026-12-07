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

test('ONE LIST 874: Google sign-in shows only when switched on with a real client id', async () => {
  const { googleOn } = await import('../src/signinFlow.ts'); const id = '1-a.apps.googleusercontent.com';
  assert.equal(googleOn({ enabled: true, clientId: id }), id);
  for (const c of [null, undefined, {}, { enabled: false, clientId: id }, { enabled: 'true', clientId: id }, { enabled: true, clientId: null }, { enabled: true, clientId: 'x' }]) assert.equal(googleOn(c), null);
});
