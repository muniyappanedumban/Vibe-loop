// R114 port of APPEAR-2/3 (c04a2e714) onto R90 Black + R110 designs: every new part is OFF unless the admin turned it on (strict);
// missing config = today's Appearance card and today's single mode for both modules.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { darkNow, isMode, startMode, applyChoice } from '../src/theme/appearanceRules';
const rd = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('Black is a dark mode and survives a restart; today\'s single saved mode still applies to both modules', () => {
  assert.equal(isMode('black'), true); assert.equal(darkNow('black', false, false), true);
  assert.equal(startMode('social', null, 'dark', undefined), 'dark'); assert.equal(startMode('chat', null, 'dark', undefined), 'dark');
  assert.deepEqual(applyChoice({ social: 'light', chat: 'light' }, { chat: 'black' }, false), { social: 'black', chat: 'black' });
});
test('every new control is strict: split, keyboard, wallpapers, colour studio, shared themes', () => {
  const e = rd('src/screens/Extras.tsx'); assert.match(e, /const splitOn = a\?\.split === true;/); assert.match(e, /a\?\.keyboard\?\.enabled === true && Platform\.OS === 'ios'/); assert.match(e, /a\?\.wallpapers\?\.enabled === true \?/);
  const w = rd('src/chat/Wallpaper.tsx'); assert.doesNotMatch(w, /enabled !== false|w && w\.enabled === false/); assert.equal((w.match(/w\?\.enabled !== true\) return null/g) ?? []).length, 2);
  const t = rd('src/screens/ThemeStudio.tsx'); assert.match(t, /if \(a\?\.colorStudio\?\.enabled !== true && a\?\.sharedThemes\?\.enabled !== true\) return null;/);
  const c = rd('src/theme/appearance.ts'); assert.match(c, /if \(enabled !== true\) \{ await AsyncStorage\.removeItem\(MYC_KEY\); return; \}/);
});
test('the design dark tint and Black still apply per module', () => {
  const c = rd('src/theme/appearance.ts'); assert.match(c, /TOKENS\.social\?\.dark\?\.primary/); assert.match(c, /TOKENS\.chat\?\.dark\?\.primary/);
  assert.match(c, /applyHushDark\(cur\.chat === 'black' \|\| oldBlack\)/); assert.match(c, /if \(black\) Object\.assign\(CC, AMOLED\.CC\)/);
});
test('theme code look-up handles the per-IP limit (429) and a second report (409) in plain words (vibeloop8 read)', () => {
  const t = rd('src/screens/ThemeStudio.tsx'); assert.match(t, /e\?\.status === 429 \?/); assert.match(t, /e\?\.status === 409 \? \$t\("app\.screens\.ThemeStudio\.already_reported", "You already reported this theme"\)/);
});
