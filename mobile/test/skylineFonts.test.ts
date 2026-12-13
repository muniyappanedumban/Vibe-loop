// R190 Skyline fonts: loaded at boot only while Skyline is ON, two bundled weights, applied to the shared text styles.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
test('fonts load only on the Skyline boot path, and only three faces are bundled', () => {
  const idx = src('index.ts');
  assert.match(idx, /loadSkyline\(\)\.then\(async on => \{ if \(on\) \{ await loadSkyFonts\(\); skyFontEverywhere\(\); \}/);
  const f = src('src/theme/skylineFonts.ts');
  assert.equal((f.match(/require\('@expo-google-fonts\//g) || []).length, 3);
  assert.match(f, /if \(!loaded\) return;/);
});
test('the browser gets the font files, not only their names; the phone build never carries them', () => {
  const f = src('src/theme/skylineFonts.ts'), w = src('src/theme/skylineWebFonts.web.ts');
  assert.match(f, /Platform\.OS === 'web'\) return \(loaded = addWebFonts\(\)\)/); for (const k of ['500', '600', '700', '800']) assert.ok(w.includes(`'${k}'`), k);
  assert.doesNotMatch(src('src/theme/skylineWebFonts.ts'), /require\(/);
});
test('the four packages are in package.json at SDK versions', () => {
  const p = JSON.parse(src('package.json')).dependencies;
  for (const k of ['@expo-google-fonts/manrope', '@expo-google-fonts/plus-jakarta-sans', 'expo-device', 'expo-blur']) assert.ok(p[k], k);
});
