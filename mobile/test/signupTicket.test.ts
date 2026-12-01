import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { rememberTicket, currentTicket, forgetTicket, withTicket } from '../src/lib/signupTicket';
test('V10: the register ticket is kept in memory and sent with both verify calls; nothing sent without one', () => {
  forgetTicket(); assert.deepEqual(withTicket({ email: 'a@b.co' }), { email: 'a@b.co' });
  rememberTicket({ signupTicket: 'tk_123' }); assert.equal(currentTicket(), 'tk_123');
  assert.deepEqual(withTicket({ identifier: '@x', code: '1' }), { identifier: '@x', code: '1', ticket: 'tk_123' });
  rememberTicket({}); assert.equal(currentTicket(), null, 'an older server sends none');
  rememberTicket({ signupTicket: 'x'.repeat(61) }); assert.equal(currentTicket(), null, 'oversized ignored');
  rememberTicket({ signupTicket: 'tk_2' }); forgetTicket(); assert.equal(currentTicket(), null);
});
test('wired: register remembers (after clearing), both verifies send, sign-in forgets; never persisted', () => {
  const s = readFileSync('src/lib/sync.ts', 'utf8');
  assert.match(s, /\{ forgetTicket\(\); const r = await call<[^>]*>\('POST', '\/auth\/register'/); assert.match(s, /rememberTicket\(r\); return r;/);
  assert.match(s, /'\/auth\/register\/verify', withTicket\(/); assert.match(s, /'\/auth\/otp\/verify', withTicket\(/);
  assert.match(s, /async function finishLogin\(r: any\) \{\n  forgetTicket\(\);/);
  assert.doesNotMatch(readFileSync('src/lib/signupTicket.ts', 'utf8'), /AsyncStorage|SecureStore|console\./);
});
