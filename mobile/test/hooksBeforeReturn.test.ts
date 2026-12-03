import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
import ts from 'typescript';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

// "Rendered more hooks than during the previous render": a component returned early on one render and called a hook after that return on the next.
// Every function component and hook: a statement that can return, then a hook called by a later statement (also with a type, useState<T>(), or inside another call).
const root = join(import.meta.dirname, '..');
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
function early(src: string): string[] {
  const sf = ts.createSourceFile('a.tsx', src, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX); const out: string[] = [];
  const find = (n: ts.Node, hit: (n: ts.Node) => boolean): ts.Node | undefined => (ts.isFunctionLike(n) ? undefined : hit(n) ? n : ts.forEachChild(n, c => find(c, hit)));
  const hook = (n: ts.Node) => ts.isCallExpression(n) && /^(React\.)?use[A-Z]\w*$/.test(n.expression.getText());
  const visit = (n: ts.Node) => {
    if (ts.isFunctionLike(n) && (n as any).body && ts.isBlock((n as any).body)) {
      let ret = false;
      for (const s of (n as any).body.statements as ts.Statement[]) {
        const h = ret && find(s, hook); if (h) { out.push(`${sf.getLineAndCharacterOfPosition(h.getStart()).line + 1}: ${h.getText().slice(0, 60)}`); break; }
        if (find(s, ts.isReturnStatement)) ret = true;
      }
    }
    ts.forEachChild(n, visit);
  };
  visit(sf); return out;
}
test('no component calls a hook after an early return', () => {
  const bad = [...files(join(root, 'src')), join(root, 'App.tsx')].flatMap(f => early(__RFS(f, 'utf8')).map(x => `${f.slice(root.length + 1)}:${x}`));
  assert.deepEqual(bad, []);
});
test('the check sees the fault it is for', () => {
  assert.equal(early('function A() {\n  if (!st) return null;\n  const [k, setK] = useState<number | null>(null);\n  return null;\n}\n').length, 1);
  assert.equal(early('function A() {\n  if (!st) return null;\n  const s = smartOn(useConfig(c => c.cfg) as any, 1);\n  return null;\n}\n').length, 1);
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
