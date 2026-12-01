// vibeloop2 98cfdf2c: folded comments show their reason until tapped (both comment places).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('folded comments', () => {
  const f = readFileSync(new URL('../src/components/Folded.tsx', import.meta.url), 'utf8'); assert.match(f, /if \(!folded \|\| open\)/); assert.match(f, /· Tap to see/);
  for (const n of ['Micro.tsx', 'Social.tsx']) assert.match(readFileSync(new URL('../src/screens/' + n, import.meta.url), 'utf8'), /<Folded folded=\{\(\w as any\)\.folded\}/, n);
});
