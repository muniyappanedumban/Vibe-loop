import { test } from 'node:test'; import assert from 'node:assert/strict';
import { storySecs } from '../src/lib/storyRoom';
test('story length', () => {
  assert.equal(storySecs(0), 5);      // a picture
  assert.equal(storySecs(-1), 15);    // a video, length not known yet
  assert.equal(storySecs(22.4), 22.4);
  assert.equal(storySecs(300), 60);
  assert.equal(storySecs(1), 3);
});
