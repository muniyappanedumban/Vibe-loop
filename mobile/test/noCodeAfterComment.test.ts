// Guard (8 Dec): a `//` comment must end its line. A comment that swallows code on the same line silently removes that code
// (SignIn.tsx line 43 lost its state hooks this way and the app crashed at start). This fails on any such line in src/.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.(ts|tsx)$/.test(f) ? [p] : []; });
// code, not prose: a declaration (const x = / const [a, b] =), a hook call, or a return of a value
const CODE = /\b(const|let|var) (\[[^\]]*\]|\{[^}]*\}|\w+) (=|:)|\buse(State|Effect|Ref|Memo|Callback)[<(]|;\s*return\b/;

test('no line puts code after a // comment (the comment would swallow it)', () => {
  const bad: string[] = [];
  for (const f of walk(join(process.cwd(), 'src'))) {
    __RFS(f, 'utf8').split('\n').forEach((line, i) => {
      const m = / \/\/ /.exec(line);   // a comment with a space before it; URLs (https://) have no space before //
      if (m && CODE.test(line.slice(m.index))) bad.push(`${f.split('/src/')[1]}:${i + 1}`);
    });
  }
  assert.deepEqual(bad, []);
});
