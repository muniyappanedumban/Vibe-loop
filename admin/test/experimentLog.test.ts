// L1644 experiment log page: every change sends a reason; no edit or delete call exists.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/pages/ExperimentLog.tsx', import.meta.url), 'utf8');
test('every POST carries a reason, and the page never edits or deletes an entry', () => {
  const at = [...src.matchAll(/method: 'POST'/g)].map(m => m.index ?? 0);
  assert.ok(at.length >= 4);
  for (const i of at) assert.match(src.slice(i, i + 200), /\breason\b/);
  assert.doesNotMatch(src, /method: '(PUT|PATCH|DELETE)'/);
});
