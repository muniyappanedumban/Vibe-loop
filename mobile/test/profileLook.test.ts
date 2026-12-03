// R110: profile header and settings sections per design. No design on = exactly today's.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { profileLook, settingsTiles } from '../src/theme/designLook';
test('no design (and the designs in the other lane) keep today\'s profile header and settings list', () => {
  for (const d of [null, undefined, 'saffron', 'clean', 'midnight'] as const) { assert.equal(profileLook(d, false), null); assert.equal(settingsTiles(d), false); }
});
test('Stage puts the name on the cover, Tiles makes number tiles, Aura centres a sheet', () => {
  assert.equal(profileLook('stage', false)!.nameOnCover, true); assert.equal(profileLook('tiles', true)!.statTiles, true);
  assert.ok(profileLook('aura', true)!.sheet); assert.equal(profileLook('aura', true)!.center, true); assert.equal(settingsTiles('tiles'), true);
});
test('the name is drawn once: on the cover or under it, never both', () => {
  const s = readFileSync(new URL('../src/components/ProfileHero.tsx', import.meta.url), 'utf8');
  assert.equal((s.match(/accessibilityRole="header"/g) ?? []).length, 2);
  assert.match(s, /look\?\.nameOnCover \? null : <Text style=\{\[T\.h1, mid\]\}/);
});
