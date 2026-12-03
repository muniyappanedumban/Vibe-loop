import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { appealWords, readBlocked, useBlocked } from '../src/lib/blockedPost.ts';
import { moveTo } from '../src/lib/accountScope.ts';
const D = { code: 'blocked_content', message: "This can't be posted", rule: 'gambling', warning: 1, of: 3, suspended: false, appeal: '/speakup' };   // safety_rules.py check()
test('only the server’s own refusal opens it', () => {
  assert.deepEqual(readBlocked(403, D), { rule: 'gambling', warning: 1, of: 3, suspended: false });
  for (const [s, d] of [[200, D], [400, D], [403, 'Account suspended'], [403, { code: 'trust_needed' }], [403, null], [403, undefined]] as [number, any][]) assert.equal(readBlocked(s, d), null);
  assert.deepEqual(readBlocked(403, { code: 'blocked_content', warning: 'x' }), { rule: '', warning: 0, of: 0, suspended: false });
  assert.match(appealWords(readBlocked(403, D)!), /blocked \(gambling\)/);
});
test('one person’s warning is gone before the next account is active', () => {
  moveTo('a', () => {}); useBlocked.setState({ b: readBlocked(403, D) }); moveTo('b', () => assert.equal(useBlocked.getState().b, null));
});
test('suspended: their session is over and Speak Up refuses them, so the way to appeal is signing in again', () => {
  const s = readFileSync('src/components/BlockedPost.tsx', 'utf8'); assert.match(s, /b\.suspended \? <Btn [^\n]*navigate\('SignIn'\)[^\n]*\n\s*: <Btn [^\n]*navigate\('SpeakUp'/);
});
test('a suspended person without a sign-in gets the way in that works, and the gate is opened first so the next refusal brings them back', () => {
  const s = readFileSync('src/screens/Privacy.tsx', 'utf8'); assert.match(s, /useGate\.setState\(\{ kind: null, message: '' \}\); navigation\.reset\(\{ index: 0, routes: \[\{ name: 'SignIn' \}\] \}\); \}\} \/>\}<\/Card>/);
});
test('a refused sign-in never opens the page of the account that is active on the phone', () => {
  const s = readFileSync('src/lib/api.ts', 'utf8'); const a = s.indexOf("path.startsWith('/auth/')) data.detail = SUSPENDED_SIGN_IN"), b = s.indexOf("useGate.setState({ kind: 'suspended'"); assert.ok(a > 0 && a < b);
});
