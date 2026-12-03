// Curated 047: the preview says what the server will say.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { checks, contrast, PAIRS } from '../src/lib/contrast';
test('known ratios, and a pair just under the limit is not rounded up', () => {
  assert.equal(contrast('#000000', '#FFFFFF'), 21); assert.equal(Math.round(contrast('#777777', '#FFFFFF') * 100) / 100, 4.48);
  const c = checks({ bg: '#FFFFFF', surface: '#FFFFFF', ink: '#777777', primary: '#1E4C80', accent: '#0E7C86' }); assert.deepEqual([c[0].ok, c[0].ratio], [false, 4.4]); assert.deepEqual(c.map(x => x.ok), [false, false, true, true]);
});
test('the same pairs and limits as the server', () => {
  const py = readFileSync(new URL('../../backend/app/user_themes.py', import.meta.url), 'utf8');
  for (const [fg, bg, need] of PAIRS) assert.ok(py.includes(`("${fg}", "${bg}", ${need.toFixed(1)},`), `${fg}/${bg}`);
});
