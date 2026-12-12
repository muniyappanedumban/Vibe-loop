// Owner, 12 Dec: phone first, the @ID last (features.phoneFirstSignup, OFF). The order, the one @ID field, and what stays as it was.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('the steps: number, code, date of birth, name, then the @ID last; the e-mail step only while the admin asks for it', () => {
  const s = src('screens/PhoneFirst.tsx');
  assert.match(s, /\['phone', 'code', 'dob', 'name', \.\.\.\(emailRequired \? \(\['email'\] as Step\[\]\) : \[\]\), 'id'\]/);
  assert.match(s, /setEmailRequired\(r\.emailRequired\)/);      // the server's answer (access.emailRequiredAtSignup), not a guess in the app
  assert.match(s, /step === 'done' && me\.current \? <ShareProfileCard/);   // "@ID is yours": the existing card (QR, share, copy)
});

test('the screen opens only behind the switch, and the other ways in stay', () => {
  const s = src('screens/SignIn.tsx');
  assert.match(s, /phoneFirstSignup === true/);
  assert.match(s, /pf && !prm\?\.add && !prm\?\.other && !prm\?\.handoff/);
  assert.match(src('screens/PhoneFirst.tsx'), /navigation\.replace\('SignIn', \{ other: true \}\)/);
});

test('an existing number is signed in by the same routing as the other sign-in screen', () => {
  assert.match(src('screens/PhoneFirst.tsx'), /await goHomeAfterLogin\(navigation, r\)/);
  assert.match(src('screens/NewSignIn.tsx'), /await goHomeAfterLogin\(navigation, r\)/);
});

test('one @ID field for sign-up and for changing it: live check, suggestions, allowed characters, random ID', () => {
  const h = src('components/HandlePicker.tsx');
  for (const w of ['/handles/check?h=', '/handles/random', 'st.suggestions.map', 'HandlePicker.allowed']) assert.ok(h.includes(w), w);
  assert.match(src('screens/PhoneFirst.tsx'), /<HandlePicker /);
  const me = src('chat/screens/Me.tsx');
  assert.match(me, /<HandlePicker /); assert.doesNotMatch(me, /30 \* 86400_000/);      // no 30-day wait written into the app: the admin's setting decides
});

test('only what the server allows can be typed as an @ID', async () => {
  const { bareHandle, handleFormOk } = await import('../src/components/HandlePicker.tsx').catch(() => ({ bareHandle: null, handleFormOk: null } as any));
  if (!bareHandle) return;      // the component imports react-native: skipped where it can't load; the regex is checked below
  assert.equal(bareHandle('@Ana nya!#'), 'ananya'); assert.equal(handleFormOk('ab'), false); assert.equal(handleFormOk('a.b_1'), true);
});

test('the allowed characters are the server\'s (a-z 0-9 . _, 3 to 20)', () => {
  assert.ok(src('components/HandlePicker.tsx').includes('/^[a-z0-9._]{3,20}$/'));
});

test('your own @ID can be forwarded into a Hush chat from the card', () => {
  const card = readFileSync('src/components/ShareProfileCard.tsx', 'utf8'); const pf = readFileSync('src/screens/PhoneFirst.tsx', 'utf8');
  assert.match(card, /onForward \? <Btn/); assert.match(pf, /name: 'ShareToChat', params: \{ type: 'profile'/);
});
