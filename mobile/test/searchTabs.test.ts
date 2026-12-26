// R187 §2: the search tabs show only while their switch is exactly true, and the chosen tab is asked of the server.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/screens/SearchAll.tsx', import.meta.url), 'utf8');
const shipped = readFileSync(new URL('../src/lib/defaultFeatures.ts', import.meta.url), 'utf8');
test('eight tabs, each but All behind its own switch', () => {
  for (const k of ['all', 'people', 'posts', 'videos', 'hashtags', 'places', 'audio', 'businesses']) assert.match(s, new RegExp(`key: '${k}'`));
  assert.match(s, /TABS\.filter\(x => \(!x\.flag \|\| feats\?\.\[x\.flag\] === true\) && \(glowShown\(\)/);
});
test('a tab switched off falls back to All, and the chosen tab is sent', () => {
  assert.match(s, /const tab = tabs\.some\(x => x\.key === tabPick\) \? tabPick : 'all';/);
  assert.match(s, /\$\{tab !== 'all' \? `&tab=\$\{tab\}` : ''\}/); assert.match(s, /\[q, priv, on, tries, tab(, author)?(, bySort)?\]/);
});
test('released tabs ship ON, the new Audio tab does not', () => {
  for (const k of ['People', 'Posts', 'Videos', 'Hashtags', 'Places', 'Businesses']) assert.match(shipped, new RegExp(`'searchTab${k}'`));
  assert.doesNotMatch(shipped, /'searchTabAudio'/);
});
