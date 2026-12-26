// 20 Dec audit gap: every Pressable/Touchable is announced to a screen reader (a role, a label, or hidden on purpose); tappable Text has a role.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import { touchPlaces } from '../scripts/touch-places.mjs';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
const tagEnd = (s: string, i: number) => { let d = 0; for (let j = i; j < s.length; j++) { const c = s[j]; if (c === '{') d++; else if (c === '}') d--; else if (c === '>' && d === 0 && s[j - 1] !== '=') return j; } return -1; };
test('touch targets carry a role or a label', () => {
  const bad: string[] = [];
  for (const f of files(new URL('../src', import.meta.url).pathname)) {
    const s = __RFS(f, 'utf8');
    for (const m of s.matchAll(/<(Pressable|TouchableOpacity|TouchableHighlight)\b/g)) {
      const t = s.slice(m.index!, tagEnd(s, m.index! + m[0].length) + 1);
      if (!/accessibilityRole|accessibilityLabel|accessible=\{false\}|accessibilityElementsHidden|\{\.\.\./.test(t)) bad.push(`${f.split('/src/')[1]}:${s.slice(0, m.index).split('\n').length}`);
    }
  }
  assert.deepEqual(bad, []);
});
// 26 Dec: 211 places (words, chips, page dots) were 15 to 38 px high. They keep their look and get a hitSlop; "node scripts/touch-places.mjs --write" does it for new ones.
test('every touch place is big enough for a finger: 40 px, or 24 where another button stands right above or below it', () => {
  const r = touchPlaces(); assert.ok(r.total > 1000, 'the search still sees the buttons'); assert.deepEqual(r.bad, []);
});
