// A read whose line broke is asked once more while the device says it is online; a refusal or a second break is not (27 Dec, bad network).
import test from 'node:test'; import assert from 'node:assert/strict'; import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs';
const ts = createRequire(import.meta.url)('typescript');
test('once more after a short wait, then no more', () => {
  const src = readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  const a = src.indexOf('export const ONCE_MORE_MS'), z = src.indexOf('\n', src.indexOf('export function onceMore'));
  const out: any = {}; new Function('exports', ts.transpileModule(src.slice(a, z), { compilerOptions: { module: 1, target: 9 } }).outputText)(out);
  assert.equal(out.onceMore(0, true), 800); assert.equal(out.onceMore(0, undefined), 800); assert.equal(out.onceMore(0, false), null); assert.equal(out.onceMore(1, true), null);
  assert.match(src, /quick\.again\(asked\) \?\? onceMore\(asked/);      // the speed part's own answer comes first; this is the floor
});
