// R72 photo tags: the tap spot is never null (web sends offsetX, phones locationX).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { tagSpot } from '../src/lib/tagSpot';
test('phone, web, nothing, outside', () => {
  assert.deepEqual(tagSpot({ locationX: 50, locationY: 25 }, 100), { x: 0.5, y: 0.25 });
  assert.deepEqual(tagSpot({ offsetX: 20, offsetY: 80 }, 100), { x: 0.2, y: 0.8 });
  assert.deepEqual(tagSpot({}, 100), { x: 0.5, y: 0.5 });
  assert.deepEqual(tagSpot(null, 0), { x: 0.5, y: 0.5 });
  assert.deepEqual(tagSpot({ locationX: -5, locationY: 500 }, 100), { x: 0, y: 1 });
});
