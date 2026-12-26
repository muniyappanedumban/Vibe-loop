// U22 (26 Dec): a sentence that goes on to a value ("Until" 5 pm) holds the place of that value, so a language that says it the other way round can.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs';
import { sayWith } from '../src/lib/sayWith.ts';

test('the value goes where the language wants it', () => {
  assert.equal(sayWith('Until {x}', '5 pm'), 'Until 5 pm');
  assert.equal(sayWith('{x} तक', '5 pm'), '5 pm तक');
  assert.equal(sayWith('{y} of {x}', 7, 0), '0 of 7');
  assert.equal(sayWith('{x} में से {y}', 7, 2), '7 में से 2');
});
test('a translation made before the text had a place keeps the old order; nothing known leaves no "undefined"', () => {
  assert.equal(sayWith('तक', '5 pm'), 'तक 5 pm');
  assert.equal(sayWith('में से', 7, 2), '2 में से 7');
  assert.equal(sayWith('By {x}', undefined), 'By '); assert.equal(sayWith('द्वारा', null), 'द्वारा');
  assert.equal(sayWith('By {x}', '$& {y}'), 'By $& {y}');
});
test('no text ends in a joining word with its value outside', () => {
  const root = new URL('../src/', import.meta.url).pathname; const bad: string[] = [];
  const R = /\$t\((['"])([\w.]+)\1, ?(['"])(?:[^'"`{}]* )?(?:until|by|from|to|for|in|at|with|about|after|before|up to)\3\)\} \$?\{(?!\$t|sayWith)/i;
  for (const f of readdirSync(root, { recursive: true }) as string[]) if (/\.tsx$/.test(f)) readFileSync(root + f, 'utf8').split('\n').forEach((l, i) => { const m = R.exec(l); if (m) bad.push(`${f}:${i + 1} ${m[2]}`); });
  assert.deepEqual(bad, ['screens/extras/B3.tsx:172 app.screens.extras.B3.to']);
});
