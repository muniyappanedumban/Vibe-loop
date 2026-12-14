// A copy of somebody's data is a whole file: never cut short, never one long shared text (Android can't share a long one).
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('my data, Hush export, RAJI data, notes, Brain Map and a chat are saved as files', () => {
  for (const p of ['screens/Privacy.tsx', 'chat/screens/HushSettings.tsx', 'screens/RjiPanel.tsx', 'screens/planShare.tsx', 'screens/Library.tsx', 'chat/screens/Chats.tsx']) {
    const s = src(p); assert.match(s, /saveText\(/, p); assert.doesNotMatch(s, /90000|Share\.share\(\{[^}]*message: (json|text|data|d\.csv|ms\.map)/, p);
  }
  assert.match(src('lib/savePng.ts'), /createFile\(`\$\{name\}\.\$\{ext\}`, mime\)\.write\(data, how\)/);
});
test('exporting a chat reads every message and refuses a half-read one', () => { const s = src('chat/screens/Chats.tsx'); assert.match(s, /await collect\(\[c\]\)/); assert.match(s, /d\.missed\) throw/); });
test('Android: a picture or video goes to the gallery, and a folder is asked for only if that fails; a PDF still asks', () => {
  const s = src('lib/savePng.ts'); const a = s.slice(s.indexOf("'android'")); assert.ok(a.indexOf('toGallery(g.uri); return true') > 0 && a.indexOf('toGallery') < a.indexOf('pickDirectoryAsync')); assert.match(a, /\^\(image\|video\)/);
  assert.match(src('lib/gallery.ts'), /toGallery = async \(localUri: string\) => \{ await \(await lib\(\)\)/);
});
