import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { captionMissing } from '../src/lib/captionRule';
test('caption optional with media, needed only with nothing to post', () => {
  assert.equal(captionMissing('', true), false);
  assert.equal(captionMissing('   ', true), false);
  assert.equal(captionMissing(undefined, true), false);
  assert.equal(captionMissing('', false), true);
  assert.equal(captionMissing('hi', false), false);
});
test('no posting screen demands a caption any more', () => {
  for (const f of ['src/screens/PostMedia.tsx', 'src/screens/Studio.tsx', 'src/screens/AudioStudio.tsx'])
    assert.doesNotMatch(readFileSync(f, 'utf8'), /Write a caption first|Add a caption for your audio/, f);
});
