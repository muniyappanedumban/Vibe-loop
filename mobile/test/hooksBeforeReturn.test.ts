import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

// "Rendered more hooks than during the previous render": a component returned early on one render and called a hook after that return on the next.
// A rough check of every function component: a top-level `return` (two-space indent), then a top-level `use…(` call later in the same component.
const root = join(import.meta.dirname, '..');
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
function early(src: string): string[] {
  const out: string[] = []; let inComp = false, ret = -1;
  src.split('\n').forEach((l, i) => {
    if (/^(export )?(default )?function [A-Z]\w*\(/.test(l)) { inComp = true; ret = -1; return; }
    if (!inComp) return;
    if (/^\}/.test(l)) { inComp = false; return; }
    if (/^  (if \(.*\) )?return\b/.test(l) && !/^  return \(/.test(l)) ret = ret < 0 ? i : ret;
    if (ret >= 0 && /^  \S/.test(l) && /(^|[;{]\s*|=\s*)(use[A-Z]\w*)\(/.test(l.replace(/=>[^;]*/g, ''))) { out.push(`${i + 1}: ${l.trim().slice(0, 60)}`); ret = -1; }
  });
  return out;
}
test('no component calls a hook after an early return', () => {
  const bad = [...files(join(root, 'src')), join(root, 'App.tsx')].flatMap(f => early(__RFS(f, 'utf8')).map(x => `${f.slice(root.length + 1)}:${x}`));
  assert.deepEqual(bad, []);
});
test('the check sees the fault it is for', () => {
  assert.equal(early('export default function A() {\n  const [l] = useState(true);\n  if (l) return null;\n  const rm = useReduceMotion();\n  return (\n    null);\n}\n').length, 1);
  assert.equal(early('export default function A() {\n  const rm = useReduceMotion();\n  if (rm) return null;\n  return (\n    null);\n}\n').length, 0);
});
