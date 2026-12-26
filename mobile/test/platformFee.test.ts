import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const ROOT = new URL('../src/', import.meta.url).pathname; const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : []; });
test('the app never names a platform fee of its own: before the server answers there is none, and what was charged is shown as charged', () => {
  const all = walk(ROOT).map(f => [f.slice(ROOT.length), __RFS(f, 'utf8')] as const); assert.ok(all.length > 300);
  assert.deepEqual(all.filter(([, s]) => /PLATFORM_FEE|platformFee: 0\.\d*[1-9]/.test(s)).map(([f]) => f), []); assert.match(all.find(([f]) => f === 'lib/config.ts')![1], /fees: \{ platformFee: 0 \}/);
});
