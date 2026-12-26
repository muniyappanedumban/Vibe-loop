// APK 215 walk (vibeloop1, 13 Dec), faults 4, 7 and 8.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mayAskPlace } from '../src/lib/locationConsent.ts';
import { skyName } from '../src/lib/lexicon.ts';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
const req = (d: string) => d === 'terms' || d === 'privacy';

test('the place question waits for the Terms page', () => {
  assert.equal(mayAskPlace(null, req), false, 'papers not loaded: wait');
  assert.equal(mayAskPlace(null, req, true), true, 'an old server never answers: the wait ends');
  assert.equal(mayAskPlace({ needsConsent: ['terms'] }, req), false);
  assert.equal(mayAskPlace({ needsConsent: ['terms'] }, req, true), false, 'an open Terms page is never skipped by the wait');
  assert.equal(mayAskPlace({ needsConsent: ['marketing'] }, req), true, 'an optional paper does not hold it');
  assert.equal(mayAskPlace({ needsConsent: [] }, req), true);
  const h = src('components/LocationConsentHost.tsx');
  assert.match(h, /!ready \|\| !online\(\)/); assert.match(h, /if \(!ask \|\| papers\) return null/);
});

test('the Glow/Hush switch and the floating Hush button take Skyline colours', () => {
  const m = src('components/ModuleSwitch.tsx');
  assert.match(m, /skG \? mainOf\(skG\.c\)\.grad : VIVID/); assert.match(m, /skH \? mainOf\(skH\.c\)\.grad : AQUA/);
  assert.match(m, /shadowColor: skH\.c\.accent/);
  assert.ok(!/noGreen\('#00806F'\)/.test(m));
});

test('plain words for the feed controls and the Glow extras', () => {
  assert.equal(skyName('Streamdial'), 'Feed settings'); assert.equal(skyName('Glowplus'), 'More in Glow');
  assert.ok(!src('components/Signature.tsx').includes('you own your algorithm'));
  assert.ok(!src('screens/Social.tsx').includes('Capsules, Kudos'));
});

test('vibeloop7 sweep: Hush pages keep Hush colours, the title comes first, notes are not cut', () => {
  assert.match(src('theme/skylineHooks.ts'), /useContext\(SkySide\) \?\? asked/);
  const h = src('chat/screens/HushSettings.tsx');
  assert.match(h, /<SkySide\.Provider value="hush"><SettingsFinder/); assert.match(h, /<SkySide\.Provider value="hush"><FeedbackPrompt/);
  const c = src('chat/screens/Chats.tsx');
  assert.ok(c.indexOf('app.chat.screens.Chats.start_a_hush') < c.indexOf('app.chat.screens.Chats.message_yourself'));
  assert.match(src('chat/ui.tsx'), /numberOfLines=\{2\}>\{lexText\(sub\)\}/);
});

test('vibeloop9 phone check: sign-up button off state, label colour, no olive card', () => {
  const p = src('screens/PhoneFirst.tsx');
  assert.match(p, /backgroundColor: c\.surface2, borderWidth: 1, borderColor: c\.line \}\]\}><Text style=\{\[st\.ctaT, \{ color: c\.inkSoft \}\]\}>/);
  assert.ok(!p.includes("opacity: busy || !ready ? 0.55")); assert.match(p, /st\.ctaT, \{ color: mainOf\(c as any\)\.ink/);
  assert.match(src('screens/SkySignIn.tsx'), /type\.h3, \{ color: mainOf\(c\)\.ink/);
  assert.match(src('screens/Onboarding.tsx'), /hue=\{sky \? 215 : 40\}/);
});

test('APK 215: quick-tap labels go through the plain-names list', () => {
  assert.match(src('components/QuickTaps.tsx'), /<Lx s=\{t\.label\} \/>/);
  assert.equal(skyName('Seek'), 'Search'); assert.equal(skyName('Save Stack'), 'Saved'); assert.equal(skyName('New Blink'), 'New story'); assert.equal(skyName('Stream prefs'), 'Feed settings');
});

test('first start, 14 Dec: one permission question a day, the place question on the Glow side only, and the other-ways link opens the full page', () => {
  const h = src('components/LocationConsentHost.tsx'), p = src('lib/push.ts'), s = src('screens/SignIn.tsx');
  assert.match(h, /module !== 'social' \|\| await P\.askedToday\(\)\) return; await P\.markAsked\(\)/); assert.match(p, /if \(await askedToday\(\)\) return false;/);
  assert.match(s, /!prm\?\.other && on && !prm\?\.add && prm\?\.tab !== 'up' \? 'new' : 'all'/); assert.doesNotMatch(src('screens/SkySignIn.tsx'), />VL</);
});

test('a place answer given before is still sent at start (14 Dec: a comment had swallowed that line)', () => {
  assert.match(src('components/LocationConsentHost.tsx'), /^\s*else if \(s\) send\(account, s\.choice, trigger\)/m);
});
