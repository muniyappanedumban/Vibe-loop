// R190: the global Skyline theme is built only from the shared token file (light + dark slot), for Glow and Hush.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('skylineTheme takes every colour from skyColors', () => {
  const s = readFileSync(new URL('../src/theme/skylineTheme.ts', import.meta.url), 'utf8');
  assert.match(s, /const l = skyColors\(m, 'light'\), d = skyColors\(m, 'dark'\);/);
  assert.doesNotMatch(s, /#[0-9A-Fa-f]{6}/);
  assert.match(s, /social: mod\('glow'\), chat: mod\('hush'\)/);
});
