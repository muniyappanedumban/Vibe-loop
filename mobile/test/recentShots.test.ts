import test from 'node:test'; import assert from 'node:assert/strict';
import { toggleOrder, pickedFromAsset } from '../src/lib/recentShots';
test('recent shots: tap order kept, second tap removes, limit holds', () => {
  assert.deepEqual(toggleOrder(['a'], 'b', 3), ['a', 'b']); assert.deepEqual(toggleOrder(['a', 'b'], 'a', 3), ['b']); assert.deepEqual(toggleOrder(['a', 'b'], 'c', 2), ['a', 'b']);
});
test('recent shots: a phone video becomes a picked video', () => {
  const f = pickedFromAsset({ uri: 'file:///x/clip.mov', mediaType: 'video', duration: 12 }); assert.equal(f.kind, 'video'); assert.equal(f.durationSec, 12); assert.equal(f.name, 'clip.mov');
});
