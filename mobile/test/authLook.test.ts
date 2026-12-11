// R106: Stage/Aura first screens. No design on = exactly today's colours.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { authLook } from '../src/theme/authLook';
test('no design keeps today\'s look', () => {
  assert.deepEqual(authLook(null), { night: ['#24242E', '#0E1838'], hero: ['#1B2F86', '#0B1F24'], heroRadius: 30, blobs: null, align: 'left', moji: true, kicker: false, accent: null });
});
test('Stage and Aura differ from today and from each other', () => {
  const st = authLook('stage'), au = authLook('aura');
  assert.notDeepEqual(st, authLook(null)); assert.notDeepEqual(st, au); assert.ok(st.heroRadius < au.heroRadius);
});
test('sign-in and onboarding take the look from the active design only', () => {
  const si = readFileSync(new URL('../src/screens/SignIn.tsx', import.meta.url), 'utf8'); const ob = readFileSync(new URL('../src/screens/Onboarding.tsx', import.meta.url), 'utf8');
  // R190: Skyline's gradient while skyline is ON, else the active design's hero.
  assert.match(si, /colors=\{\(sky \? sky\.c\.gradient : authLook\(design\(\)\)\.hero\)/);
  assert.doesNotMatch(si, /'#1B2F86', '#0B1F24'/);
  assert.equal((ob.match(/authLook\(design\(\)\)\.night/g) ?? []).length, 2); assert.doesNotMatch(ob, /'#24242E', '#0E1838'\]/);
});
test('Stage swaps the emoji row for a kicker, Aura centres', () => { assert.equal(authLook('stage').moji, false); assert.equal(authLook('stage').kicker, true); assert.equal(authLook('aura').align, 'center'); });
