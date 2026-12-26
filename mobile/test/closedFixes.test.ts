// Fixes closed earlier in docs/MASTER_GAP_REGISTER.csv that had no test of their own: each one fails here if it is taken out again.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const at = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');

test('INDIA-006, STUDIO-008: the cover is on Edit profile, optional and removable; only the display name is needed', () => {
  const s = at('screens/EditProfile.tsx');
  assert.match(s, /onPress=\{\(\) => pick\('cover'\)\}/); assert.match(s, /Add a cover photo \(optional\)/); assert.match(s, /cover: null/);
  assert.match(s, /Only your display name is needed\. Everything else is optional\./);
});
test('STUDIO-003: Moods and Local groups say that saved items are shown when there is no connection', () => {
  const s = at('chat/screens/People.tsx');
  for (const w of ['Moods', 'Local groups']) assert.ok(s.includes(`<OfflineNote what="${w}" />`), w);
  assert.ok(at('chat/screens/UpdatesSimple.tsx').includes('<OfflineNote what="Moods" />'));
  assert.match(at('chat/OfflineNote.tsx'), /if \(netOn\) return null;/);
});
test('STUDIO-004: Glow home, Discover and the full-screen videos have an offline mark', () => {
  const s = at('screens/Social.tsx');
  assert.match(s, /<OfflinePill style=/); assert.equal(s.match(/<OutboxBanner /g)!.length >= 2, true); assert.match(at('screens/Discover.tsx'), /<OutboxBanner /);
  assert.match(at('components/OfflinePill.tsx'), /if \(online\) return null;/);
});
test('STUDIO-007: a row shows the arrow only when it opens something', () => {
  for (const f of ['components/UI.tsx']) assert.ok(at(f).match(/right \?\? \(onPress \? <Icon name="chevron"/g)!.length >= 2, f);
});
test('STUDIO-014: a comment without words, sticker or file is left out of the post preview', () => {
  assert.match(at('screens/Social.tsx'), /p\.comments\.filter\(x => x\.moji != null \|\| x\.mediaUrl \|\| x\.text\?\.trim\(\)\)\.slice\(-2\)/);
});
test('A11Y-1: the visible label of a text box names the box', () => {
  const s = at('components/UI.tsx');
  assert.match(s, /'aria-labelledby': lid/); assert.match(s, /nativeID=\{lid\}/); assert.equal(s.match(/accessibilityLabel=\{p\.label \?\? p\.placeholder\} \{\.\.\.link\}/g)!.length, 2);
});
test('INDIA-009: an own filter and light can be saved (newest first, MAX_PRESETS at most), kept on the phone and removed', () => {
  const s = at('lib/presets.ts'), e = at('components/MediaEditor.tsx');
  assert.match(s, /presets: \[\{ \.\.\.p, id: [^\]]+\}, \.\.\.s\.presets\]\.slice\(0, MAX_PRESETS\)/); assert.match(s, /s\.presets\.filter\(x => x\.id !== id\)/); assert.match(s, /createJSONStorage\(\(\) => AsyncStorage\)/);
  assert.match(e, /usePresets\(/); assert.match(e, /MAX_PRESETS/);
});
