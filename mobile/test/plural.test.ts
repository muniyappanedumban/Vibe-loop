// UX gap 38 (owner, 26 Dec): one place picks the word that goes with a number (lib/plural: plural and count), with Indian grouping.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { plural, count } from '../src/lib/plural.ts';

test('plural gives the "one" word only for exactly one', () => {
  assert.equal(plural(1, 'photo', 'photos'), 'photo');
  for (const n of [0, 2, 1.5, 21, 100]) assert.equal(plural(n, 'photo', 'photos'), 'photos', String(n));
});
test('count writes the whole number the Indian way, then the word', () => {
  assert.equal(count(1, 'photo', 'photos'), '1 photo');
  assert.equal(count(3, 'photo', 'photos'), '3 photos');
  assert.equal(count(0, 'vote', 'votes'), '0 votes');
  assert.equal(count(120000, 'view', 'views'), '1,20,000 views');
});
test('a phone whose engine has no Intl.PluralRules gets the same words', async () => {
  const keep = (Intl as any).PluralRules; (Intl as any).PluralRules = undefined;
  try {
    const m = await import('../src/lib/plural.ts?without-plural-rules');
    assert.equal(m.plural(1, 'photo', 'photos'), 'photo');
    assert.equal(m.count(2, 'photo', 'photos'), '2 photos');
    assert.equal(m.plural(0, 'photo', 'photos'), 'photos');
  } finally { (Intl as any).PluralRules = keep; }
});
