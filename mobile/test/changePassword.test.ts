import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { newPasswordNote, passwordReady } from '../src/lib/passwordRules.ts';
test('says early what the server would refuse', () => {
  for (const p of ['Ab1', 'alllower1', 'ALLUPPER1', 'NoNumberHere']) assert.ok(newPasswordNote('x', p, p), p);
  assert.ok(newPasswordNote('Same1234', 'Same1234', 'Same1234')); assert.ok(newPasswordNote('x', 'Good12345', 'Other1234')); assert.equal(newPasswordNote('x', 'Good12345', 'Good12345'), null); assert.equal(newPasswordNote('', '', ''), null);
});
test('the code is needed only with two-step sign-in', () => {
  assert.equal(passwordReady('old', 'Good12345', 'Good12345', false, ''), true); assert.equal(passwordReady('old', 'Good12345', 'Good12345', true, ''), false); assert.equal(passwordReady('old', 'Good12345', 'Good12345', true, '123456'), true);
  assert.equal(passwordReady('', 'Good12345', 'Good12345', false, ''), false); assert.equal(passwordReady('old', 'Good12345', '', false, ''), false);
});
test('strict switch, the server\'s words shown, fields cleared after every answer, nothing covers the page', () => {
  const s = readFileSync('src/screens/ChangePassword.tsx', 'utf8'); assert.match(s, /passwordChange === true/); assert.match(s, /clear\(\); setDone\(true\)/); assert.match(s, /clear\(\); setErr\(e\?\.status \? e\.message/);
  assert.match(readFileSync('src/screens/Security.tsx', 'utf8'), /passwordChange === true/); assert.match(readFileSync('src/lib/quietRules.ts', 'utf8'), /'ChangePassword'/);
});
test('sign-in and "confirm it\'s you" show what the server says', () => {
  assert.match(readFileSync('src/screens/SignIn.tsx', 'utf8'), /catch \(e: any\) \{ if \(refusedByServer\(e\)\) setPw\(''\); show\(e\.message, 'err'\); \}/); assert.match(readFileSync('src/components/StepUpHost.tsx', 'utf8'), /setErr\(e\.message\)/);
});
