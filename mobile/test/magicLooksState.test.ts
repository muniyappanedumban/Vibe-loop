// Magic filters (features.magicEdit): the list of looks says when it is coming, when it failed (Try again) and when there is none.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/components/MagicEdit.tsx', import.meta.url), 'utf8');
test('the looks have a waiting, a failed and an empty state', () => {
  assert.match(src, /looks === null \? <LoadState loading=\{!looksErr\} err=\{looksErr\} onRetry=\{loadLooks\}/);
  assert.match(src, /looks !== null && !looks\.length \? <Text/);
  assert.doesNotMatch(src, /magic\/filters'\)\.then\([^)]*\)\.catch\(\(\) => \{\}\)/);
});
