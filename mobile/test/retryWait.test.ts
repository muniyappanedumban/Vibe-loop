// After a server restart every phone must not come back in the same second (27 Dec, servers under load).
import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const ts = createRequire(import.meta.url)('typescript');
test('reconnect waits grow, stay under 30 s and are spread over their own length', () => {
  const src = readFileSync(new URL('../src/lib/realtime.ts', import.meta.url), 'utf8');
  const fn = src.slice(src.indexOf('export function retryWait'), src.indexOf('\n', src.indexOf('export function retryWait')));
  const js = ts.transpileModule(fn, { compilerOptions: { module: 1, target: 9 } }).outputText; const out: any = {}; new Function('exports', js)(out);
  for (const n of [1, 2, 3, 5, 9]) { const lo = out.retryWait(n, () => 0), hi = out.retryWait(n, () => 0.999); assert.ok(lo < hi && hi <= 30_000 && lo >= 500 && lo * 2 >= hi, `${n}: ${lo} ${hi}`); }
  assert.ok(out.retryWait(2, () => 0) > out.retryWait(1, () => 0.999));
  assert.ok(new Set(Array.from({ length: 50 }, () => out.retryWait(4))).size > 20);      // not the same second for everyone
});
