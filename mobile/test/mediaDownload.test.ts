// R90 / §5: post menu saves media with the label, or without it (a separate unlock: 402). OFF unless features.mediaDownloads === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('a Drop can be saved only where the server says so, and its author can allow others', () => {
  const R = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8'); const s = R('screens/Social.tsx'), m = R('components/SaveMedia.tsx');
  assert.match(s, /features\.mediaDownloads === true/); assert.equal(s.split('{dlOn ? <SaveMedia postId={p.id}').length, 3);   // my own menu and everybody else's
  assert.match(m, /'GET', `\$\{path\}\/download-settings`/); assert.match(m, /if \(!o\) return null/); assert.match(m, /it\?\.clean && !o\.mine \? row\([^\n]*save_clean/); assert.match(m, /save_marked/);   // vl5tab-filters 6176ca287: others save with the watermark, or without it where the server allows assert.match(m, /o\.mine && o\.items\.length \? row\([^\n]*allow, o\.downloads\)/);
  assert.doesNotMatch(s + m, /with VibeLoop label/);   // the saved file doesn't always carry one
});
