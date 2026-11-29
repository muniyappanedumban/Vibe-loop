import test from 'node:test';
import assert from 'node:assert/strict';
import { changeFailure, passwordProblem } from '../src/lib/passwordRules';

const OK = 'abcdefgh-ijklm';
test('accepts a good password', () => assert.equal(passwordProblem('old', OK, OK), null));
for (const [why, cur, a, b] of [['short', 'old', 'abcdefgh-ijkl', 'abcdefgh-ijkl'], ['spaces', 'old', ' '.repeat(20), ' '.repeat(20)], ['repeats', 'old', 'abcab'.repeat(4), 'abcab'.repeat(4)],
  ['mismatch', 'old', OK, OK + 'x'], ['same as current', OK, OK, OK], ['too long', 'old', OK.repeat(20), OK.repeat(20)], ['emoji count once', 'old', '😀😁😂🤣😃😄😅', '😀😁😂🤣😃😄😅']] as const)
  test('refuses: ' + why, () => assert.ok(passwordProblem(cur, a, b)));
test('a 422 body is never shown', () => assert.ok(!changeFailure(422, 'my secret').text.includes('secret')));
test('server text is shown for 400, 403, 409', () => { for (const s of [400, 403, 409]) assert.equal(changeFailure(s, 'why').text, 'why'); });
test('no answer or a server error does not claim nothing changed', () => { for (const s of [0, 500, 502]) { const r = changeFailure(s, 'x'); assert.ok(r.maybeChanged && !/nothing was changed/i.test(r.text)); } });
test('refusals say nothing changed', () => { for (const s of [400, 403, 409, 422, 429]) assert.equal(changeFailure(s, 'x').maybeChanged, false); });
import { wipeAfterAway } from '../src/lib/passwordRules';
test('away: at once without 2FA; 2 minutes with it or when unknown; a clock moved back wipes', () => {
  assert.ok(wipeAfterAway(0, false)); for (const m of [true, null]) { assert.ok(!wipeAfterAway(119_999, m)); assert.ok(wipeAfterAway(120_000, m)); assert.ok(wipeAfterAway(-1, m)); }
});
import { cleanCode, codeLooksComplete } from '../src/lib/passwordRules';
test('authenticator and recovery codes are both accepted', () => {
  for (const c of ['123456', 'ab12-cd34-ef56-7890', 'ab12cd34ef567890']) assert.ok(codeLooksComplete(cleanCode(c)));
  for (const c of ['', '12345', '1234567', 'ab12-cd34', 'abcdef']) assert.ok(!codeLooksComplete(cleanCode(c)));
  assert.equal(cleanCode(' ab12-CD34 \n'), 'ab12-CD34'); assert.equal(cleanCode('a'.repeat(40)).length, 24);
});
