// Android: a RefreshControl whose colours go from a list to nothing gets an empty list, and the app crashes when the page closes
// (CircularProgressDrawable.stop, vivo V2058 22 Dec 00:49, ArrayIndexOutOfBounds length=0). So every one always names at least one colour.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
const src = new URL('../src/', import.meta.url);
test('every pull-to-refresh always has a colour', () => {
  let seen = 0;
  for (const f of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.tsx$/.test(f)) continue;
    for (const m of readFileSync(new URL(f, src), 'utf8').matchAll(/<RefreshControl[\s\S]*?\/>/g)) {
      seen++; const c = m[0].match(/\bcolors=\{(.+?\])\}/)?.[1];
      assert.ok(c && !/undefined|null|\[\s*\]/.test(c), `${f}: ${m[0].slice(0, 200)}`);
    }
  }
  assert.ok(seen >= 3);
});
