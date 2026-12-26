import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const FILES = ['Extras', 'Passport', 'Library', 'Travel', 'Security', 'OutboxScreen', 'Privacy', 'LevelUp', 'GlowCreator', 'LifeReel'];
const GREEN = /(?<![\w(])'#(0D795C|2FB67C|14B88D|0E8C8C|19A79B|0EA5A0|0E7C86|E7F8EE)'/i;
test('no bare green or teal on these screens: each goes through noGreen()/noGreenSoft()', () => {
  for (const f of FILES) assert.doesNotMatch(__RFS(`src/screens/${f}.tsx`, 'utf8'), GREEN, f);
});
test('noGreen keeps the colour while Skyline is off (set only by skylineSoftInk)', () => {
  const t = __RFS('src/theme/skylineTheme.ts', 'utf8');
  assert.match(t, /let skyGreen: [^=]+= null;/);
  assert.match(t, /export const noGreen = \(hex: string\) => skyGreen\?\.solid \?\? hex;/);
  assert.equal((t.match(/skyGreen = \{/g) || []).length, 1);
});
test('navy heroes go through skyHero() (OFF keeps them)', () => {
  for (const f of ['Extras', 'Library', 'CreatorHub']) assert.doesNotMatch(__RFS(`src/screens/${f}.tsx`, 'utf8'), /colors(=\{|: )\['#(1B2F86|22389F|5B4CF5)'/, f);
  assert.match(__RFS('src/theme/skylineTheme.ts', 'utf8'), /export const skyHero = \(colors: \[string, string\]\): \[string, string\] => skyGrad \?\? colors;/);
});
