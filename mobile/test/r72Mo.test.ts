// R72 shared wrapper: every proposed motion has a kind + trigger; the wrapper reads the key through useMotion (switch + Reduce Motion).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { R72 } from '../src/lib/r72Kinds.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('300 R72 keys, all in the catalogue, each with a known effect', () => {
  const cat = new Set(JSON.parse(__RFS(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')).map((r: any) => r.key));
  const keys = Object.keys(R72); assert.equal(keys.length, 300);
  for (const k of keys) { assert.ok(cat.has(k), k); assert.ok(['pop', 'rise', 'slide', 'shimmer', 'wobble'].includes(R72[k][0]), k); }
});
test('Mo: off or unknown → still; tap motions never play on mount', () => {
  const s = __RFS(new URL('../src/lib/motionKit.tsx', import.meta.url), 'utf8');
  assert.match(s, /export function Mo\(/); assert.match(s, /on=\{on && !!r\}/); assert.match(s, /changesOnly=\{!appear\}/);
});
