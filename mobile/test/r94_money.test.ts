// R94 evidence (money), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('$14 money stays OFF until the admin switches it on: useMoney needs features.money === true (and the sub-flag)', () => {
  const s = src('src/screens/Money2.tsx'); assert.match(s, /export const useMoney = \(flag: string \| undefined, kind: PayKind \| null\) => useConfig\(s => s\.cfg\.features\.money === true && \(!flag \|\| s\.cfg\.features\[flag\] === true\) && \(kind === null \|\| payShown\(s\.cfg, kind\)\)\)/);
  assert.match(src('src/screens/Money.tsx'), /it\.route === 'CashFlow' \? moneyOn/);   // Cash Flow menu item hidden while OFF
});
