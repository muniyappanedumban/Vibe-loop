// Polish batch (19 Dec): screens whose lists still wait on a bare spinner with no skeleton. The number may only go down.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const MAX = 0; // every list screen uses ListLoading now; keep it at 0
function walk(d: string): string[] { return readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.tsx') ? [p] : []; }); }

test('screens with spinner-only lists do not grow', () => {
  const left = walk('src/screens').filter(f => { const s = readFileSync(f, 'utf8'); return s.split("\n").some(l => /<ActivityIndicator[^>]*color=\{C\.violet\}/.test(l) && !/send_now/.test(l)) && !/ListLoading|Skeleton/.test(s); });
  assert.ok(left.length <= MAX, 'new spinner-only screens: ' + left.join(', '));
});

test('ListStates keeps the old look when the switch is off', () => {
  const s = readFileSync('src/components/ListStates.tsx', 'utf8');
  assert.match(s, /useFeature\('lookCompact'\)/);
  assert.doesNotMatch(s, /[\u{1F300}-\u{1FAFF}]/u);
});
