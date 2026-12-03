import test from 'node:test';
import assert from 'node:assert/strict';
import { ZOOMS, nextFlash, zoomStep } from '../src/lib/zapTools.ts';

test('zoom stays inside what there is, and never goes past the phone', () => {
  assert.equal(zoomStep(0, -1), 0); assert.equal(zoomStep(0, 1), 1); assert.equal(zoomStep(ZOOMS.length - 1, 1), ZOOMS.length - 1);
  assert.ok(ZOOMS.every((z, i) => z >= 0 && z <= 1 && (i === 0 || z > ZOOMS[i - 1])));
});
test('flash goes round: off, auto, on', () => { assert.deepEqual([nextFlash('off'), nextFlash('auto'), nextFlash('on')], ['auto', 'on', 'off']); });
