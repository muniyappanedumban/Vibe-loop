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

test('no green while Skyline is on: money, mint and their soft fills become the module blue (owner rule)', () => {
  const s = readFileSync(new URL('../src/theme/skylineTheme.ts', import.meta.url), 'utf8');
  assert.match(s, /Object\.assign\(C, \{ money: g\.accent, moneySoft: g\.surface2, mint: g\.accent, mintSoft: g\.surface2 \}\)/);
  assert.match(s, /CC\.money = h\.accent/);
});

test('Skyline ON: the dark Hush sunSoft (teal-green) becomes the quiet fill (tab vibeloop4)', () => {
  const t = readFileSync(new URL('../src/theme/skylineTheme.ts', import.meta.url), 'utf8');
  assert.match(t, /if \('sunSoft' in CC\) CC\.sunSoft = h\.surface2;/);
});
