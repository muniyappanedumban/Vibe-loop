// "Text strings must be rendered within a <Text>" (iOS simulator, 12 Dec): spaces left on the same line between a tag or an
// expression and a {/* comment */} are a text node. In a View or ScrollView that is a red screen on a phone; the web forgives it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = new URL('..', import.meta.url).pathname;
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
test('no spaces between a tag or expression end and a JSX comment on the same line', () => {
  const bad: string[] = [];
  for (const f of [...files(join(root, 'src')), join(root, 'App.tsx')]) __RFS(f, 'utf8').split('\n').forEach((l, n) => {
    for (const m of l.matchAll(/(<([A-Za-z.]+)\b[^<>]*[^/=]>|\})([ \t]+)\{\/\*/g)) if (!(m[2] && m[2].endsWith('Text'))) bad.push(`${f.slice(root.length)}:${n + 1}`);
    // also a self-closing tag, a fragment or a style object (}}>) before the spaces (InAppVideo, SkylineProfileCard, Chats mood, 12 Dec)
    if (/(\/>|<>|\}\}>)[ \t]+\{\/\*/.test(l)) bad.push(`${f.slice(root.length)}:${n + 1}`);
  });
  assert.deepEqual(bad, []);
});
