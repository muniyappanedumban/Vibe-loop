import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
// r236 API map (vibeloop4): every call path is readable; no path ends in a variable action segment like `/${action}`.
test('no api() path builds its action segment from a variable', () => {
  const dir = new URL('../src/', import.meta.url);
  const hits = readdirSync(dir).filter(f => /\.tsx?$/.test(f)).flatMap(f => readFileSync(new URL(f, dir), 'utf8').split('\n').map((l, i) => /api\([^)]*\/\$\{action\}/.test(l) ? `${f}:${i + 1}` : '').filter(Boolean));
  assert.deepEqual(hits, []);
  assert.match(readFileSync(new URL('pages.tsx', dir), 'utf8'), /`\/business\/campaigns\/\$\{id\}\/pause`/);
});
