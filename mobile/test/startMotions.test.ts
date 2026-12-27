// Sign-in and welcome motions: each has one renderer on a real element, the welcome's OFF by default, sign-in's ON (owner 27 Dec); all off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const SIGN = ['bg', 'title_rise', 'tabs_slide', 'fields_rise', 'error_shake', 'tick_draw', 'approve_radar', 'send_code'].map(x => `both.signin_${x}`).concat('both.r72_shared_resend_code_timer');
const WELCOME = ['intro_lens_sweep', 'intro_voice_wave', 'splash_aura', 'splash_beads', 'splash_loops_join', 'splash_ripple', 'splash_letters', 'splash_credit', 'intro_tiles_fan', 'intro_bubbles', 'intro_typing', 'intro_orbit', 'intro_title_wipe', 'intro_text_rise', 'intro_page_dots', 'intro_next'].map(x => `both.${x}`);
for (const [file, keys] of [['SignIn', SIGN], ['Onboarding', WELCOME]] as const) test(`${file}: exactly these motions are played`, () => {
  const s = at(`../src/screens/${file}.tsx`); const found = [...s.matchAll(/<Ev [^>]*?motionKey="(both\.\w+)"/g)].map(m => m[1]); assert.deepEqual(found.sort(), [...keys].sort());
  for (const k of keys) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), k.startsWith('both.signin_'), k); /* owner 27 Dec: better movement on sign-in, so its own are on; the admin can still stop each */ assert.equal(placeAllowed(ROWS[k], { motion: { places: { [k]: false } } }, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
test('a slide\'s motions play when that slide comes into view, not while it is off screen', () => {
  const s = at('../src/screens/Onboarding.tsx'); for (const k of ['intro_tiles_fan', 'intro_bubbles', 'intro_title_wipe', 'intro_text_rise']) assert.match(s, new RegExp(`both\\.${k}"[^>]*when=\\{n === i`));
});
test('Memberships: a joinable tier and the locked-posts title play theirs, OFF by default', () => {
  const s = at('../src/screens/Memberships.tsx'); for (const k of ['glow.r132_creators_membership_tier', 'glow.r132_creators_exclusive_lock']) { assert.equal(s.split(`<Ev motionKey="${k}"`).length + s.split(`key={t.id} motionKey="${k}"`).length, 3, k); assert.equal(ROWS[k].default, false); }
});
test('what is already on screen never fades out to play: welcome slides and the Snakes & Ladders line', () => {
  const s = at('../src/screens/Onboarding.tsx'); for (const m of s.matchAll(/both\.intro_\w+" kind="(\w+)" when=\{n === i/g)) assert.equal(m[1], 'pop');
  assert.match(at('../src/screens/MokshaPatam.tsx'), /<Fx on=\{moHop && busy\} kind="pop" changesOnly trigger=\{busy\}>/);
});
