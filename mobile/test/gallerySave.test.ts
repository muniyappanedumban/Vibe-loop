import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// Owner OK 12 Dec (expo-media-library, admin control): save-to-gallery under features.mediaDownloads; auto-save own posts under
// features.autoSaveOwnPosts AND the person's settings.autoSaveOwn; both OFF by default.
const g = readFileSync(new URL('../src/lib/gallery.ts', import.meta.url), 'utf8');
test('gallery saves are switch-gated and write-only', () => {
  assert.match(g, /Platform\.OS === 'web' \|\| !on\('mediaDownloads'\)\) \{ await Linking\.openURL\(url\); return 'browser'; \}/);
  assert.match(g, /requestPermissionsAsync\(true\)/);
  assert.match(g, /on\('autoSaveOwnPosts'\) && .*autoSaveOwn === true/);
  assert.match(g, /catch \{ \/\* the post is out/);
});
test('Save and Studio use it; the setting row is gated', () => {
  assert.match(readFileSync(new URL('../src/components/SaveMedia.tsx', import.meta.url), 'utf8'), /await saveUrlToGallery\(/);
  assert.match(readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), /arrived\(same\); autoSaveOwn\(local\?\.uri\);/);
  assert.match(readFileSync(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /\{autoSaveOn && Platform\.OS !== 'web' \? <Row icon="download"/);
  assert.match(readFileSync(new URL('../package.json', import.meta.url), 'utf8'), /"expo-media-library": "~58\./);
});
