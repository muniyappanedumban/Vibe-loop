// Owner's phone, 15 Dec 2026: white words on a pale Home background in glass, a grey frame inside glass cards, and a settings card a screen high.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { wallVeil } from '../src/theme/wallVeil.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = fileURLToPath(new URL('../src', import.meta.url)); const rd = (p: string) => __RFS(`${root}/${p}`, 'utf8');
test('a wallpaper never hides the words: a veil when it and the look disagree, none when they agree', () => {
  for (const c of ['#EAF4F4', '#FFF4E0', '#F3E8FF', '#E3F2FD']) { assert.match(wallVeil([c], true) ?? '', /^rgba\(8,11,28,0\.\d+\)$/); assert.equal(wallVeil([c], false), null); }
  assert.equal(wallVeil(['#05090B'], true), null); assert.match(wallVeil(['#05090B'], false) ?? '', /^rgba\(255,255,255/);
  assert.ok(wallVeil(null, true) && wallVeil(null, false));      // a photo: always
});
test('the Home background shows only when the admin turned it on', () => assert.match(rd('screens/Social.tsx'), /wallpapers\?\.home === true\);[^\n]*\n(?:[^\n]*\n)?  if \(!may\) return null;/));
test('glass panels have no shadow (Android draws it inside them)', () => {
  assert.match(rd('components/UI.tsx'), /borderWidth: 1, \.\.\.NO_SHADOW \} : null;/); assert.match(rd('screens/Social.tsx'), /skyHome\.glass\.line, \.\.\.NO_SHADOW/); assert.match(rd('chat/ui.tsx'), /skyT\.glass\.line, borderWidth: 1, shadowOpacity: 0, elevation: 0/);
});
test('a switch at the end of a Row is a Toggle: a ToggleRow there has its own label in no width, one letter a line', () => {
  for (const f of (readdirSync(root, { recursive: true }) as string[]).filter(x => x.endsWith('.tsx'))) assert.doesNotMatch(rd(f), /right=\{\s*(<[A-Z]\w*[^>]*>\s*)?<ToggleRow/, f);
});
test('buttons that ask for room along a line are never put straight in a column (a 200-high gap on Hush Me)', () => assert.match(rd('components/SkylineProfileCard.tsx'), /flexDirection: 'row' \}\}>\{\/\*[^*]*\*\/\}<SkylineButtons/));
test('a text post keeps its words readable on a pale colour', () => { assert.match(rd('screens/Social.tsx'), /s\.thoughtT, \{ color: readable\(p\.bg \?\? C\.violet\)/); assert.match(rd('screens/Money.tsx'), /color: inkOn\(p\.bg \?\? C\.violet\)/); });
