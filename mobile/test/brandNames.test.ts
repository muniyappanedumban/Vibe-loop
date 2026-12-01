// R81 part B: no other platform's name in these user-visible strings.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('no third-party names in the song-link placeholder or settings search words', () => {
  assert.ok(!/spotify/i.test(__RFS(new URL('../src/screens/extras/B11.tsx', import.meta.url), 'utf8')));
  assert.ok(!/instagram|youtube/i.test(__RFS(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8')));
});
