import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/extra.tsx', import.meta.url), 'utf8'), at = s.indexOf('const search = (v: string) =>'), f = s.slice(at, s.indexOf('const stHits', at));
test('the place search asks once after the last letter, and an older answer never replaces a newer one', () => {
  assert.match(f, /window\.clearTimeout\(later\.current\); const n = \+\+turn\.current, mine = \(\) => n === turn\.current/); assert.match(f, /isPin \? 0 : 300\)/);
  assert.equal((f.match(/if \(mine\(\)\)|if \(!mine\(\)\)/g) ?? []).length, 4);      // the PIN, the places, the failure and the end of the wait
});
test('it says when nothing was found and when the search did not answer, with a way to ask again', () => {
  assert.match(s, /said === 'none' && !stHits\.length && <li[^>]*role="status">Nothing found for/); assert.match(s, /said === 'failed' && <li[^>]*role="alert">The search did not answer\. <button[^>]*onClick=\{\(\) => search\(q\)\}>Try again/);
  assert.doesNotMatch(f, /catch\(\(\) => \{\}\)/);
});
