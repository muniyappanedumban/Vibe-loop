// R81 part B: no other platform's name in these user-visible strings.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('no third-party names in the song-link placeholder or settings search words', () => {
  assert.ok(!/spotify/i.test(readFileSync(new URL('../src/screens/extras/B11.tsx', import.meta.url), 'utf8')));
  assert.ok(!/instagram|youtube/i.test(readFileSync(new URL('../src/screens/SettingsFinder.tsx', import.meta.url), 'utf8')));
});
