import { test } from 'node:test'; import assert from 'node:assert/strict';
import { nextMode } from '../src/lib/makeSwipe';
test('swipe left goes on, right goes back, short swipes and ends stay', () => {
  assert.equal(nextMode('post', -120), 'thought'); assert.equal(nextMode('thought', -120), 'story'); assert.equal(nextMode('story', -120), 'story');
  assert.equal(nextMode('story', 120), 'thought'); assert.equal(nextMode('post', 120), 'post'); assert.equal(nextMode('thought', 30), 'thought');
});
