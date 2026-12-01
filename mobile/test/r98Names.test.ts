// R98 (owner-approved names): Duet→Pairclip, Spaces→Nooks, Shorts→Flicks, Highlights→Glints, Remix→Twist, Streaks→Flames.
// Display text only: every English fallback in $t(...), the lexicon display words, data lists and tab labels. Internal keys and routes keep old names.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const ROOT = new URL('../src/', import.meta.url).pathname; const OLD = /\b(Duets?|Spaces|Shorts|Highlights?|Remix(?:es)?|Streaks?)\b/;
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : []; });
test('no old name in any English fallback shown to people', () => {
  const bad: string[] = [];
  for (const f of walk(ROOT)) { const s = readFileSync(f, 'utf8'); for (const m of s.matchAll(/\$t\("[^"]*", ("(?:[^"\\]|\\.)*")\)/g)) { const en = JSON.parse(m[1]); if (OLD.test(en)) bad.push(`${f.slice(ROOT.length)}: ${en}`); } }
  assert.deepEqual(bad, []);
});
test('lexicon shows the new words; tab label and data lists renamed', () => {
  const lx = readFileSync(join(ROOT, 'lib/lexicon.ts'), 'utf8'); for (const [a, b] of [['Duet', 'Pairclip'], ['Spaces', 'Nooks'], ['Remix', 'Twist'], ['Streaks', 'Flames'], ['Highlights', 'Glints'], ['Shorts', 'Flicks']]) assert.match(lx, new RegExp(`"${a}": "${b}"`));
  assert.match(readFileSync(join(ROOT, 'navigation/TabBar.tsx'), 'utf8'), /Spaces: \{ icon: 'users', label: 'Nooks' \}/);
  for (const f of ['data/genz.ts', 'data/features.ts']) assert.ok(!/\|(Duet|Remix|Streak)[^|]*\|/.test(readFileSync(join(ROOT, f), 'utf8').replace(/Streaks? with/g, '')), f);
});
