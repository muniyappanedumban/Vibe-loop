// The redesigned sign-in (owner order, 7 Dec) is behind features.newAuthUI (OFF): SignIn picks it only when the switch is ON,
// reuses today's OTP calls, and shows NO password or Google/Apple UI (those NEW parts wait for the owner's yes).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('SignIn shows the new screen only while newAuthUI is ON, and keeps the old screen otherwise', () => {
  const s = src('screens/SignIn.tsx');
  assert.match(s, /features as any\)\?\.newAuthUI === true/);
  assert.match(s, /on && !prm\?\.add && prm\?\.tab !== 'up' \? 'new' : 'all'/); assert.match(s, /form === 'new' \? <NewSignIn navigation=\{props\.navigation\} \/> : <SignInLegacy \{\.\.\.props\} \/>/); assert.match(s, /onTouchStart=\{hold\} onPointerDown=\{hold\}/);
});

test('the new sign-in reuses today\'s OTP calls and nothing new on the server', () => {
  const s = src('screens/NewSignIn.tsx');
  assert.match(s, /requestOtp\(ident\)/);
  assert.match(s, /verifyOtp\(ident, c\)/);
  assert.match(s, /goHomeAfterLogin\(navigation, r\)/);      // the same routing, moved as it was to lib/afterLogin (shared with the phone-first screen)
  assert.match(src('lib/afterLogin.ts'), /\/me\/deletion/);
});

test('the NEW parts stay out: no password field, no Google or Apple button', () => {
  const s = src('screens/NewSignIn.tsx').replace(/\/\/.*$/gm, '');   // code only, not the header comment
  assert.doesNotMatch(s, /secureTextEntry|Google|Apple|passkey|Password/);   // the copy "No password needed" is text, not a field
});

test('no emoji or © in the new screen', () => {
  const s = src('screens/NewSignIn.tsx');
  assert.doesNotMatch(s, /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}©]/u);
});

test('adding an account (route.params.add) stays on the legacy screen', () => {
  assert.match(src('screens/SignIn.tsx'), /on && !prm\?\.add && prm\?\.tab !== 'up' \? 'new' : 'all'/);
});

test('Create an account opens the full sign-up (tab up) and the new screen links to it', () => {
  const n = src('screens/NewSignIn.tsx');
  assert.match(n, /navigation\.navigate\('SignIn', \{ tab: 'up' \}\)/);
  assert.match(n, /app\.screens\.NewSignIn\.create/);
  assert.match(src('screens/SignIn.tsx'), /useState<'in' \| 'up'>\(route\?\.params\?\.tab === 'up' \? 'up' : 'in'\)/);
});
