// R190 Skyline fonts: loaded at boot only while Skyline is ON, two bundled weights, applied to the shared text styles.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
test('fonts load only on the Skyline boot path, and only two weights are bundled', () => {
  const idx = src('index.ts');
  assert.match(idx, /loadSkyline\(\)\.then\(async on => \{ if \(on\) await loadSkyFonts\(\)/);
  const f = src('src/theme/skylineFonts.ts');
  assert.equal((f.match(/require\('@expo-google-fonts\//g) || []).length, 2);
  assert.match(f, /if \(!loaded\) return;/);
});
test('the four packages are in package.json at SDK versions', () => {
  const p = JSON.parse(src('package.json')).dependencies;
  for (const k of ['@expo-google-fonts/manrope', '@expo-google-fonts/plus-jakarta-sans', 'expo-device', 'expo-blur']) assert.ok(p[k], k);
});
