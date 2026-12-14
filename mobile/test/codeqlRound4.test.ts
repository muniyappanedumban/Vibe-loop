// CodeQL round 4: the @mention pattern escapes every regex character of the handle.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { why } from '../src/chat/catchUpRules';
test('a handle with a dot matches only itself', () => {
  assert.equal(why('hi @a.b', 'a.b'), 'mention');
  assert.equal(why('hi @axb', 'a.b'), null);
});
