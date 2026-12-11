import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const FILES = ['Extras', 'Passport', 'Library', 'Travel', 'Security', 'OutboxScreen', 'Privacy', 'LevelUp', 'GlowCreator', 'LifeReel'];
const GREEN = /(?<![\w(])'#(0D795C|2FB67C|14B88D|0E8C8C|19A79B|0EA5A0|0E7C86|E7F8EE)'/i;
test('no bare green or teal on these screens: each goes through noGreen()/noGreenSoft()', () => {
  for (const f of FILES) assert.doesNotMatch(readFileSync(`src/screens/${f}.tsx`, 'utf8'), GREEN, f);
});
test('noGreen keeps the colour while Skyline is off (set only by skylineSoftInk)', () => {
  const t = readFileSync('src/theme/skylineTheme.ts', 'utf8');
  assert.match(t, /let skyGreen: [^=]+= null;/);
  assert.match(t, /export const noGreen = \(hex: string\) => skyGreen\?\.solid \?\? hex;/);
  assert.equal((t.match(/skyGreen = \{/g) || []).length, 1);
});
