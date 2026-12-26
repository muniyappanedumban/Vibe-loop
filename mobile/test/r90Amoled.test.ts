// R90: AMOLED (pure black) appearance. OFF by default: the choice shows only with features.amoledTheme === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const rd = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('black mode is a dark mode with a true-black background', () => {
  const s = rd('src/theme/appearance.ts');
  const r = rd('src/theme/appearanceRules.ts'); assert.match(r, /mode === 'dark' \|\| mode === 'black' \|\|/);   // R114 port: per-module modes (CHANGED_EXPECTATIONS)
  assert.match(s, /bg: '#000000'/); assert.match(s, /if \(black\) Object\.assign\(C, AMOLED\.C\)/); assert.match(s, /applyGlowDark\(cur\.social === 'black' \|\| oldBlack\)/);
  assert.match(r, /\|\| v === 'black';/);   // a saved Black is read back (isMode)
});
test('the Black option is behind amoledTheme === true and falls back to Dark when switched off', () => {
  const s = rd('src/screens/Extras.tsx');
  assert.match(s, /amoledTheme === true/); assert.match(s, /\.\.\.\(blackOn \? \['black'\] : \[\]\)/); assert.match(s, /const fix = \(v: string\) => \(blackOn \|\| v !== 'black' \? v : 'dark'\);/);
});

// blackFallback copied out of the source (appearance.ts imports react-native, which node can't load)
const ap = rd('src/theme/appearance.ts'); const line = ap.slice(ap.indexOf('export const blackFallback'), ap.indexOf('export const AMOLED'));
const blackFallback = new Function('return ' + line.replace(/^export const blackFallback = \(m: AppearanceMode, features: [^)]+\): AppearanceMode \| null =>/, '(m, features) =>').replace(/;\s*$/, ''))() as (m: string, f: any) => string | null;
test('Black falls back to Dark once the server config has amoledTheme off; nothing else moves', () => {
  assert.equal(blackFallback('black', { amoledTheme: false }), 'dark');
  assert.equal(blackFallback('black', {}), 'dark');
  assert.equal(blackFallback('black', { amoledTheme: true }), null);
  assert.equal(blackFallback('black', null), null);            // config not loaded yet: wait, don't guess
  assert.equal(blackFallback('dark', { amoledTheme: false }), null);
  assert.equal(blackFallback('light', {}), null);
});
test('the fallback is wired at start-up and on every config change', () => {
  const ix = rd('index.ts'); assert.match(ix, /blackFallback\(appearanceMode\('social'\), f\), ch = blackFallback\(appearanceMode\('chat'\), f\)/); assert.match(ix, /const f = st\.loadedAt \? st\.cfg\?\.features : null;/); assert.match(ix, /useConfig\.subscribe\(check\)/);
});
