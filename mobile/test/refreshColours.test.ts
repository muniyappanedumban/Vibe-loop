// Android: a RefreshControl whose colours go from a list to nothing gets an empty list, and the app crashes when the page closes
// (CircularProgressDrawable.stop, vivo V2058 22 Dec 00:49, ArrayIndexOutOfBounds length=0). So every one always names at least one colour.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = new URL('../src/', import.meta.url);
test('every pull-to-refresh always has a colour', () => {
  let seen = 0;
  for (const f of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.tsx$/.test(f)) continue;
    for (const m of __RFS(new URL(f, src), 'utf8').matchAll(/<RefreshControl[\s\S]*?\/>/g)) {
      seen++; const c = m[0].match(/\bcolors=\{(.+?\])\}/)?.[1];
      assert.ok(c && !/undefined|null|\[\s*\]/.test(c), `${f}: ${m[0].slice(0, 200)}`);
    }
  }
  assert.ok(seen >= 3);
});
