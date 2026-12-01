// vibeloop2 98cfdf2c: folded comments show their reason until tapped (both comment places).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('folded comments', () => {
  const f = __RFS(new URL('../src/components/Folded.tsx', import.meta.url), 'utf8'); assert.match(f, /if \(!folded \|\| open\)/); assert.match(f, /· Tap to see/);
  for (const n of ['Micro.tsx', 'Social.tsx']) assert.match(__RFS(new URL('../src/screens/' + n, import.meta.url), 'utf8'), /<Folded folded=\{\(\w as any\)\.folded\}/, n);
});
