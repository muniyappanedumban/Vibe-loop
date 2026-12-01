import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { captionMissing } from '../src/lib/captionRule';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('caption optional with media, needed only with nothing to post', () => {
  assert.equal(captionMissing('', true), false);
  assert.equal(captionMissing('   ', true), false);
  assert.equal(captionMissing(undefined, true), false);
  assert.equal(captionMissing('', false), true);
  assert.equal(captionMissing('hi', false), false);
});
test('no posting screen demands a caption any more', () => {
  for (const f of ['src/screens/PostMedia.tsx', 'src/screens/Studio.tsx', 'src/screens/AudioStudio.tsx'])
    assert.doesNotMatch(__RFS(f, 'utf8'), /Write a caption first|Add a caption for your audio/, f);
});
