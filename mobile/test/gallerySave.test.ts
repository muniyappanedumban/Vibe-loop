import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// Owner OK 12 Dec (expo-media-library, admin control): save-to-gallery under features.mediaDownloads; auto-save own posts under
// features.autoSaveOwnPosts AND the person's settings.autoSaveOwn; both OFF by default.
const g = __RFS(new URL('../src/lib/gallery.ts', import.meta.url), 'utf8');
test('gallery saves are switch-gated and write-only', () => {
  assert.match(g, /Platform\.OS === 'web' \|\| !on\('mediaDownloads'\)\) \{ await Linking\.openURL\(url\); return 'browser'; \}/);
  assert.match(g, /requestPermissionsAsync\(true\)/);
  assert.match(g, /on\('autoSaveOwnPosts'\) && .*autoSaveOwn === true/);
  assert.match(g, /catch \{ \/\* the post is out/);
});
test('Save and Studio use it; the setting row is gated', () => {
  assert.match(__RFS(new URL('../src/components/SaveMedia.tsx', import.meta.url), 'utf8'), /await saveUrlToGallery\(/);
  assert.match(__RFS(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), /arrived\(same\); autoSaveOwn\(local\?\.uri\);/);
  assert.match(__RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /\{autoSaveOn && Platform\.OS !== 'web' \? <Row icon="download"/);
  assert.match(__RFS(new URL('../package.json', import.meta.url), 'utf8'), /"expo-media-library": "~58\./);
});
test('what the phone needs to take the file: the legacy library (the plain one throws in 58) and a file ending', () => {
  assert.match(g, /import\('expo-media-library\/legacy'\)/); assert.match(g, /\$\{end\}`;/);
  assert.equal('/media/a.jpg?exp=1&sig=b.c'.split('?')[0].match(/\.\w{2,5}$/)?.[0], '.jpg');
});
