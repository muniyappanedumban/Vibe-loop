import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { keysStep } from '../src/lib/codeKeys';
test('the code box opens the keyboard', () => {
  assert.equal(keysStep('android', false, false, 0), 'focus');
  assert.equal(keysStep('android', true, false, 1), 'again');      // the stuck case: focus without a keyboard
  assert.equal(keysStep('android', true, true, 1), 'done');
  assert.equal(keysStep('ios', true, false, 1), 'done'); assert.equal(keysStep('web', true, true, 0), 'done');
  assert.equal(keysStep('android', true, false, 4), 'done');      // a real keyboard: it stops
});
test('no sign-in page hides its code in a 1-dot input', () => {
  for (const f of ['PhoneFirst', 'SignIn', 'SkySignIn']) { const s = fs.readFileSync(new URL(`../src/screens/${f}.tsx`, import.meta.url), 'utf8'); assert.ok(s.includes('<CodeEntry'), f); assert.ok(!/height: 1, width: 1/.test(s), f); }
});
