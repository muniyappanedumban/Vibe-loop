// R94 evidence (26), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('26 Hoods asks every hook before its first return (React hook order stays fixed)', () => {
  const s = src('src/chat/screens/People.tsx'); const body = s.slice(s.indexOf('export function Towns('), s.indexOf('\nexport function', s.indexOf('export function Towns(') + 10));
  const firstReturn = body.search(/\n\s*(if \(.*\) )?return\b/); const lastHook = Math.max(...[...body.matchAll(/\buse[A-Z]\w*\(/g)].map(m => m.index!));
  assert.ok(firstReturn > 0 && lastHook < firstReturn, 'a hook runs after an early return');
});
