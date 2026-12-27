import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
const src = fs.readFileSync(new URL('../src/theme/appearance.ts', import.meta.url), 'utf8');
test('slim pages: less room and slightly smaller words, and never for somebody who chose bigger text', () => {
  assert.match(src, /const small = slim && a\.text === 'm'/); assert.match(src, /Math\.min\(densityFactor\(d, densityAllowed\), slim \? SLIM\.space : 1\)/);
  const m = src.match(/SLIM = \{ space: ([\d.]+), text: ([\d.]+), side: (\d+) \}/)!; assert.ok(+m[1] >= 0.75 && +m[1] < 1 && +m[2] >= 0.92 && +m[2] < 1 && +m[3] >= 10);
});
test('words under 13 stay as large as they were', () => { assert.match(src, /n < 13 \|\| n > limit \? n/); assert.match(src, /small && t\.fontSize < 13\) continue/); });
test('it follows the admin switch at the next start', () => { const i = fs.readFileSync(new URL('../index.ts', import.meta.url), 'utf8'); assert.match(i, /allowSlim\(f\.slimPages === true\)/); });
