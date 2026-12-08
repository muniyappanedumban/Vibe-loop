import { test } from 'node:test';
import assert from 'node:assert/strict';
import { RECOVER_FOR_MS, worthOffering } from '../src/lib/draftLocal';

test('a device copy is offered only when recent and not empty', () => {
  const now = 1_000_000_000_000;
  assert.equal(worthOffering(null, now), false);
  assert.equal(worthOffering({ kind: 'post', body: { text: '  ' }, media: [], at: now }, now), false);
  assert.equal(worthOffering({ kind: 'post', body: { text: 'hi' }, media: [], at: now - 1000 }, now), true);
  assert.equal(worthOffering({ kind: 'post', body: {}, media: [{ uri: 'file://a', kind: 'image' }], at: now }, now), true);
  assert.equal(worthOffering({ kind: 'post', body: { text: 'hi' }, media: [], at: now - RECOVER_FOR_MS - 1 }, now), false);
});
