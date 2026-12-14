// A page has one address: the file's own address (/features/index.html) is sent to the page (/features), and never to another site.
import test from 'node:test';
import assert from 'node:assert/strict';
import { pageAddress } from '../../server/index.mjs';

test('a page file goes to its page; everything else is left alone', () => {
  assert.equal(pageAddress('/features/index.html'), '/features'); assert.equal(pageAddress('/features/loops/INDEX.HTML'), '/features/loops');
  assert.equal(pageAddress('/index.html'), '/'); assert.equal(pageAddress('/features'), null); assert.equal(pageAddress('/assets/app.js'), null); assert.equal(pageAddress('/404.html'), null);
});
test('the answer always stays on this website', () => {
  for (const bad of ['//evil.example/index.html', '/\\evil.example/index.html', '///evil.example/index.html']) { const to = pageAddress(bad); assert.ok(to.startsWith('/') && !to.startsWith('//') && !to.startsWith('/\\'), to); }
});
