// R182: a design/colour/font/text-size change reloads once (styles are drawn at start) but brings the person back to the open screen.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
test('every look reload keeps the open screen first', () => {
  for (const f of ['theme/designs.ts', 'theme/applyTheme.ts', 'theme/skylineTheme.ts', 'theme/appearance.ts'])
    for (const m of r(f).matchAll(/reloadAsync\(\)/g)) assert.match(r(f).slice(Math.max(0, m.index! - 160), m.index), /keepForLookChange\(\)/, f);
});
test('the kept screen opens after a look reload even with the resume switch off', () => {
  assert.match(r('lib/resumeScreen.ts'), /on\(\) \|\| look \? toOpen\(/);
});
