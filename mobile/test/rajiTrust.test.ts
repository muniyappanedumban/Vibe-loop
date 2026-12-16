import test from 'node:test'; import assert from 'node:assert/strict';
import { cameFrom, sharingNow, shotSize, sourceDoor } from '../src/lib/rajiTrust.ts';
const day = (t: number) => `day${t}`, say = (_: string, w: string) => w;
test('a memory says how and when it came, and an old one only when', () => {
  assert.equal(cameFrom({ by: 'chat', at: 1 }, day, say), 'You said this in a chat on day1 · sure');
  assert.equal(cameFrom({ by: 'form', at: 1, editedAt: 2 }, day, say), 'You wrote this on day1 · corrected on day2 · sure');
  assert.equal(cameFrom({ by: 'guess', at: 3 }, day, say), 'RAJI guessed it and you said yes on day3 · sure');
  assert.equal(cameFrom({ at: 4 }, day, say), 'You told RAJI on day4 · sure');
});
test('a source opens our own page or a plain web address, nothing else', () => {
  const s = { title: 't', says: '', at: null };
  assert.deepEqual(sourceDoor({ ...s, kind: 'help', slug: 'a' }), { route: 'HelpArticle', params: { slug: 'a' } });
  assert.deepEqual(sourceDoor({ ...s, kind: 'shop', productId: 'p' }), { route: 'ShopProduct', params: { id: 'p' } });
  assert.deepEqual(sourceDoor({ ...s, kind: 'site', url: 'https://a.example/x' }), { url: 'https://a.example/x' });
  for (const url of ['javascript:alert(1)', 'intent://x', '', undefined]) assert.equal(sourceDoor({ ...s, kind: 'site', url }), null);
});
test('sharing needs a yes, a living stream and time left', () => {
  assert.equal(sharingNow({ id: 'a', until: 10, alive: true }, 9), true);
  for (const x of [{ id: null, until: 10, alive: true }, { id: 'a', until: 10, alive: false }, { id: 'a', until: 9, alive: true }]) assert.equal(sharingNow(x, 9), false);
});
test('the picture is made smaller, never bigger', () => {
  assert.deepEqual(shotSize(3200, 1600), { w: 1600, h: 800 }); assert.deepEqual(shotSize(800, 600), { w: 800, h: 600 }); assert.equal(shotSize(0, 5), null);
});
