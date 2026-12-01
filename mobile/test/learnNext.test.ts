// R71 #40: read next = the following guide in the section's order, wrapping; OFF unless features.learnReadNext === true.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { readNext } from '../src/lib/learnNext.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const g = (s: string) => ({ slug: s, title: s.toUpperCase() });
test('next in order, wraps, none when alone', () => {
  assert.equal(readNext([g('a'), g('b'), g('c')], 'a')!.slug, 'b'); assert.equal(readNext([g('a'), g('b')], 'b')!.slug, 'a');
  assert.equal(readNext([g('a')], 'a'), null); assert.equal(readNext([], 'a'), null); assert.equal(readNext([g('a'), g('b')], 'zz')!.slug, 'a');
});
test('screen: switch exactly true, guides only', () => { const s = __RFS(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'); assert.match(s, /features\.learnReadNext === true/); assert.match(s, /!nextOn \|\| !guideMod/); });
