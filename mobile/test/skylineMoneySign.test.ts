// R190: under Skyline money is blue (no green), so a positive amount must say so without colour: a '+' (or an up arrow).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const r = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('Earn: per-kind amounts and the payout net say + for a gain', () => {
  const s = r('screens/Earn.tsx');
  assert.match(s, /sky = useSwitch\('skyline'\)/);
  assert.match(s, /\{sky && v > 0 \? '\+' : ''\}\{paise\(v\)\}/);
  assert.match(s, /\{e\.net > 0 \? '\+' : ''\}\{paise\(e\.net\)\}/);
});
test('CreatorBooks: a positive bold total says +, a negative one −', () => {
  const s = r('screens/CreatorBooks.tsx');
  assert.match(s, /const sky = useSwitch\('skyline'\);/);
  assert.match(s, /\{n < 0 \? '−' : sky && strong && n > 0 \? '\+' : ''\}/);
});
