import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const src = fs.readFileSync(new URL('../src/pages/StaffGoogle.tsx', import.meta.url), 'utf8'); const apiSrc = fs.readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8');

test('the Google script is loaded only after the server says the button is on', () => {
  assert.ok(src.indexOf("'/auth/staff/google/config'") < src.indexOf('accounts.google.com/gsi/client'));
  assert.match(src, /if \(!id\) return;/); assert.match(src, /if \(!id\) return null;/);
});
test('Google alone never gives a session: only a second-step ticket is accepted', () => {
  const f = apiSrc.slice(apiSrc.indexOf('export async function loginStaffGoogle'), apiSrc.indexOf('/** #352'));
  assert.ok(f.includes('mfaTicket') && !f.includes('setSession'));
});
test('the list card asks for a reason and checks each address', () => {
  assert.match(src, /reason\.trim\(\)\.length < 5/); assert.match(src, /badAddress\(list\)/); assert.match(src, /Review and save/);
});
