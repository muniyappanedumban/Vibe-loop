// Sign-in and welcome motions: each has one renderer on a real element, OFF by default, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const SIGN = ['bg', 'title_rise', 'tabs_slide', 'fields_rise', 'error_shake', 'tick_draw', 'approve_radar', 'send_code'].map(x => `both.signin_${x}`);
const WELCOME = ['splash_letters', 'splash_credit', 'intro_tiles_fan', 'intro_bubbles', 'intro_typing', 'intro_orbit', 'intro_title_wipe', 'intro_text_rise', 'intro_page_dots', 'intro_next'].map(x => `both.${x}`);
for (const [file, keys] of [['SignIn', SIGN], ['Onboarding', WELCOME]] as const) test(`${file}: exactly these motions are played`, () => {
  const s = at(`../src/screens/${file}.tsx`); const found = [...s.matchAll(/<Ev [^>]*?motionKey="(both\.\w+)"/g)].map(m => m[1]); assert.deepEqual(found.sort(), [...keys].sort());
  for (const k of keys) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
test('a slide\'s motions play when that slide comes into view, not while it is off screen', () => {
  const s = at('../src/screens/Onboarding.tsx'); for (const k of ['intro_tiles_fan', 'intro_bubbles', 'intro_title_wipe', 'intro_text_rise']) assert.match(s, new RegExp(`both\\.${k}"[^>]*when=\\{n === i`));
});
