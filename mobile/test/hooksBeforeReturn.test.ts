import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
import ts from 'typescript';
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

// The same crash without a return: a hook on the right of && || ??, or in a branch of ? :, runs on some renders only.
function skipped(src: string): string[] {
  const sf = ts.createSourceFile('a.tsx', src, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX); const out: string[] = [];
  const visit = (n: ts.Node, may: boolean) => {
    if (ts.isCallExpression(n) && may && ts.isIdentifier(n.expression) && /^use[A-Z]/.test(n.expression.text))
      out.push(`${sf.getLineAndCharacterOfPosition(n.getStart()).line + 1}: ${n.getText().slice(0, 60)}`);
    if (ts.isFunctionLike(n)) { ts.forEachChild(n, c => visit(c, false)); return; }
    if (ts.isBinaryExpression(n) && [ts.SyntaxKind.AmpersandAmpersandToken, ts.SyntaxKind.BarBarToken, ts.SyntaxKind.QuestionQuestionToken].includes(n.operatorToken.kind)) {
      visit(n.left, may); visit(n.right, true); return; }
    if (ts.isConditionalExpression(n)) { visit(n.condition, may); visit(n.whenTrue, true); visit(n.whenFalse, true); return; }
    ts.forEachChild(n, c => visit(c, may));
  };
  visit(sf, false); return out;
}
test('no hook is skipped by && || ?? or ? :', () => {
  assert.equal(skipped("const useOn = () => useFeature('a') && useFeature('b');").length, 1);
  assert.equal(skipped("const useOn = () => { const a = useFeature('a'); const b = useFeature('b'); return a && b; };").length, 0);
  const all = [...files(join(root, 'src')), join(root, 'App.tsx')];
  const bad = all.flatMap(f => skipped(readFileSync(f, 'utf8')).map(x => `${f.slice(root.length + 1)}:${x}`));
  assert.deepEqual(bad, []);
});
