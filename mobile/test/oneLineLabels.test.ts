// Owner polish 19 Dec: no one-line button, tab or header label may cut ta/hi words; others are names/previews (ellipsis on purpose).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { execSync } from 'node:child_process';
// @ts-ignore plain .mjs helper
import { scan } from '../scripts/oneLineLabels.mjs';
const BEFORE = 127;   // one-line texts without shrink (names, previews): this count may only go down
test('button, tab and header labels shrink instead of clipping', () => {
  assert.deepEqual(scan(new URL('../src', import.meta.url).pathname), []);
});
test('the other one-line texts do not grow in number', () => {
  const n = Number(execSync("grep -rn 'numberOfLines={1}' --include=*.tsx src | grep -vc adjustsFontSizeToFit || true", { cwd: new URL('..', import.meta.url).pathname }).toString().trim());
  assert.ok(n <= BEFORE, `${n} > ${BEFORE}`);
});
