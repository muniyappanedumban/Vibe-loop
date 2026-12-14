import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PHOTO, VIDEO, CATS, BOUND, defOf, isCatalogKey, lookStyle, rowOf, keyOf } from '../src/lib/filterCatalog.ts';

test('the preview rows are all there', () => {
  assert.equal(PHOTO.length, 71); assert.equal(VIDEO.length, 54); assert.equal(CATS.length, 14);
  for (const r of [...PHOTO, ...VIDEO]) assert.ok(CATS.includes(r[1] as any), r[0]);
  assert.equal(Object.keys(BOUND).length, 12); for (const n of Object.keys(BOUND)) assert.ok(PHOTO.some(r => r[0] === n), n);
});
test('keys', () => {
  assert.ok(isCatalogKey('fc_p3') && isCatalogKey('fc_v53') && !isCatalogKey('warm') && !isCatalogKey('fc_x1'));
  assert.equal(defOf('fc_p1')!.name, 'Clear Sky'); assert.equal(defOf('fc_p99'), null); assert.equal(defOf('warm'), null);
  assert.equal(defOf('fc_p2')!.wash!.blend, 'soft-light');
});
test('intensity 0 draws nothing, full draws the layers', () => {
  const f = defOf('fc_p8')!;                          // Single Screen: darker, sepia, wash, vignette, bars
  const none = lookStyle(f, 0); assert.deepEqual(none.layers, []); assert.equal(none.vignette, 0); assert.equal(none.blurRadius, 0);
  const full = lookStyle(f, 1); assert.ok(full.layers.length >= 3); assert.equal(full.frame, 'cinema'); assert.ok(full.vignette > 0.4);
  const half = lookStyle(f, 0.5); assert.ok(half.layers[0].opacity < full.layers[0].opacity);
  for (const l of full.layers) assert.ok(l.opacity > 0 && l.opacity <= 0.85);
  assert.equal(lookStyle(defOf('fc_p13')!, 1).blurRadius, 1.2);   // Studio Soft
  assert.deepEqual(lookStyle(f, NaN), full);
});
test('the row hides magic, hidden and other categories; bound lenses keep their key', () => {
  const items: any[] = [{ id: 'warm', lens: 'warm', name: 'Golden Hour', cat: 'Warm', source: 'lens', kind: 'photo' }, { id: 'fc_p1', name: 'Clear Sky', cat: 'Natural', source: 'vibe', kind: 'photo' },
    { id: 'magic:noir', name: 'Midnight Ink', cat: 'Dark', source: 'magic', kind: 'photo' }];
  assert.deepEqual(rowOf(items, [], null).map(keyOf), ['warm', 'fc_p1']);
  assert.deepEqual(rowOf(items, ['fc_p1'], null).map(keyOf), ['warm']);
  assert.deepEqual(rowOf(items, [], 'Natural').map(keyOf), ['fc_p1']);
});
