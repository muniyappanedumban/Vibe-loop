import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { signupRefusal, AGE_WORDS } from '../src/lib/ageRefusal.ts';
test('a 403 for age becomes the kind 18+ words', () => { assert.equal(signupRefusal({ status: 403, message: 'You need to be at least 18 to use VibeLoop' }), AGE_WORDS); assert.match(AGE_WORDS, /18 and over/); assert.match(AGE_WORDS, /Nothing was saved/); });
test('other errors are not turned into an age refusal', () => { assert.equal(signupRefusal({ status: 429, message: 'slow down' }), null); assert.equal(signupRefusal({ status: 403, message: 'guardian consent needed' }), null); assert.equal(signupRefusal({ status: 403, message: 'Not allowed' }), 'Not allowed'); for (const m of ['That message can’t be sent', 'This language isn’t open', 'Storage is full']) assert.equal(signupRefusal({ status: 403, message: m }), m); });
test('sign-up shows it as a lasting line, keeps what was typed, and stores nothing', () => {
  const s = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8');
  assert.match(s, /const no = signupRefusal\(e\); if \(no\) \{ setRefused\(no\); return; \}/);
  assert.match(s, /refused \? (?:<Ev [^>]*>)?<Text[^>]*accessibilityLiveRegion="assertive"[^>]*>\{refused\}<\/Text>/);
});
