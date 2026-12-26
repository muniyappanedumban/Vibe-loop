// R187 §27: the search screens' buttons are big enough to touch, have names, scale with the font size, and a long Indic label can't break a chip.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const r = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
const ui = r('src/components/UI.tsx');
const chip = ui.slice(ui.indexOf('export function Chip('), ui.indexOf('export function Tag('));

test('a chip is a 44pt touch target (40 tall plus 2 above and below)', () => {
  assert.match(ui, /chip: \{[^}]*height: tall\(40, 1\.4\)/);
  assert.match(ui, /CHIP_SLOP = \{ top: 2, bottom: 2 \}/);
  assert.match(chip, /hitSlop=\{CHIP_SLOP\}/);
});
test('an icon button is 44pt and always named', () => {
  assert.match(ui, /export function IconBtn\(\{[^}]*size = 44 \}: \{[^}]*label: string;/);
  assert.match(ui, /accessibilityLabel=\{badge \? `\$\{label\}, \$\{badge\} new` : label\}/);
});
test('a chip grows with the font size and a long label stays on one line inside it', () => {
  assert.match(chip, /maxFontSizeMultiplier=\{1\.4\} numberOfLines=\{1\} adjustsFontSizeToFit minimumFontScale=\{0\.75\} style=\{\{ flexShrink: 1,/);
  assert.match(ui, /chip: \{[^}]*maxWidth: '100%'/);
});
test('the search screens use only named controls (Chip, IconBtn, Row), never a bare Pressable', () => {
  for (const f of ['src/screens/SearchAll.tsx', 'src/screens/TopicPage.tsx', 'src/components/SearchEntry.tsx']) {
    const s = r(f);
    assert.doesNotMatch(s, /<(Pressable|TouchableOpacity)\b/, f);
    for (const m of s.matchAll(/<IconBtn\b[^>]*>/g)) assert.match(m[0], /label=/, f);
  }
});
test('the search box scales with the font size (no allowFontScaling={false})', () => {
  assert.doesNotMatch(r('src/screens/SearchAll.tsx'), /allowFontScaling=\{false\}/);
});
