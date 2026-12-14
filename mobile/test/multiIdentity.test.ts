import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseCreatorLinks, shownIdentity, type Identity } from '../src/lib/multiIdentity';
test('links are read one per line, https only, up to the limit', () => {
  assert.deepEqual(parseCreatorLinks(' https://a.example \n\nhttps://b.example', 5), { links: ['https://a.example', 'https://b.example'], bad: [], tooMany: false });
  assert.deepEqual(parseCreatorLinks('http://a.example', 5).bad, ['http://a.example']);
  assert.equal(parseCreatorLinks('https://a.ex\nhttps://b.ex', 1).tooMany, true);
});
test('creator is shown only while it exists and is allowed', () => {
  const p = { name: 'a', bio: '', avatar: null, links: [], category: null };
  const i: Identity = { active: 'creator', creatorAvailable: true, personal: p, creator: { ...p, category: 'artist' }, linksMax: 5 };
  assert.equal(shownIdentity(i), 'creator');
  assert.equal(shownIdentity({ ...i, creatorAvailable: false }), 'personal');
  assert.equal(shownIdentity({ ...i, creator: null }), 'personal');
  assert.equal(shownIdentity(null), 'personal');
});
