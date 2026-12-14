// R110: profile header and settings sections per design. No design on = exactly today's.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { profileLook, settingsTiles } from '../src/theme/designLook';
test('no design keeps today\'s profile header and settings list', () => {
  for (const d of [null, undefined] as const) { assert.equal(profileLook(d, false), null); assert.equal(settingsTiles(d), false); }
});
test('Saffron, Clean light and Midnight have their own cover, high enough for the buttons above the avatar', () => {
  for (const d of ['saffron', 'clean', 'midnight'] as const) { const l = profileLook(d, true)!; assert.ok((l.cover.height as number) >= 140, d); assert.equal(l.nameOnCover, false); assert.equal(settingsTiles(d), false); }
  assert.equal(profileLook('midnight', false)!.center, true); assert.equal(profileLook('saffron', false)!.cover.borderBottomWidth, 4);
});
test('Stage puts the name on the cover, Tiles makes number tiles, Aura centres a sheet', () => {
  assert.equal(profileLook('stage', false)!.nameOnCover, true); assert.equal(profileLook('tiles', true)!.statTiles, true);
  assert.ok(profileLook('aura', true)!.sheet); assert.equal(profileLook('aura', true)!.center, true); assert.equal(settingsTiles('tiles'), true);
});
test('the name is drawn once: on the cover or under it, never both', () => {
  const s = readFileSync(new URL('../src/components/ProfileHero.tsx', import.meta.url), 'utf8');
  assert.equal((s.match(/accessibilityRole="header"/g) ?? []).length, 2);
  assert.match(s, /look\?\.nameOnCover \? null : <Text style=\{\[T\.h1, mid[\],]/);      // R190 Skyline adds its own style after mid
});
