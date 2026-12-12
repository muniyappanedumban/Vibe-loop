// R190: the new sign-in never asks for the code twice: a second step continues in SignIn, and one code is verified once.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const ns = readFileSync(new URL('../src/screens/NewSignIn.tsx', import.meta.url), 'utf8');
const si = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8');
test('new sign-in hands its verified step to SignIn', () => {
  assert.match(ns, /navigation\.replace\('SignIn', \{ handoff: \{ ident, phoneTicket: r\.phoneTicket, mfaTicket: r\.mfaTicket/);
  assert.doesNotMatch(ns, /use the standard sign-in for now/i);
});
test('SignIn starts at the handed-over step', () => {
  assert.match(si, /hand\?\.phoneTicket \? 'account' : hand\?\.mfaTicket \? 'mfa' : 'id'/);
  assert.match(si, /useState\(hand\?\.mfaTicket \?\? ''\)/);
});
test('one code is verified once', () => { assert.match(ns, /inFlight\.current\) return/); assert.match(ns, /finally \{ inFlight\.current = false/); });
