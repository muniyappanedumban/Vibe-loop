import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mediaChanged, mediaUpdatedLabel } from '../src/lib/postVersions';

test('a media change is a new file, a removal or another order; alt text or the same list is not', () => {
  assert.equal(mediaChanged(['/media/a', '/media/b'], [{ url: '/media/a' }, { url: '/media/b' }]), false);
  assert.equal(mediaChanged(['/media/a', '/media/b'], [{ url: '/media/b' }, { url: '/media/a' }]), true);
  assert.equal(mediaChanged(['/media/a'], [{ url: '/media/a' }, {}]), true);
  assert.equal(mediaChanged(['/media/a', '/media/b'], [{ url: '/media/a' }]), true);
});

test('Media updated shows only from the second version on', () => {
  assert.equal(mediaUpdatedLabel(null), '');
  assert.equal(mediaUpdatedLabel({ mediaVersion: { n: 1 } }), '');
  assert.equal(mediaUpdatedLabel({ mediaVersion: { n: 2 } }), 'Media updated');
});
