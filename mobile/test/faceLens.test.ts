import test from 'node:test';
import assert from 'node:assert/strict';
import { LENSES, offered, place } from '../src/lib/faceLens';

test('nothing is offered unless the main switch and the lens switch are both exactly true', () => {
  assert.deepEqual(offered(undefined), []);
  assert.deepEqual(offered({ faceLens_shades: true }), []);
  assert.deepEqual(offered({ faceLenses: 'true', faceLens_shades: true }), []);
  assert.deepEqual(offered({ faceLenses: true, faceLens_shades: true, faceLens_crown: 1 }), ['shades']);
});

test('lenses sit on the face: shades on the eyes, crown above the head, and they follow a tilt', () => {
  const f = { x: 100, y: 100, width: 200, height: 260, roll: 12, leftEye: { x: 160, y: 200 }, rightEye: { x: 240, y: 200 } };
  const s = place('shades', f); assert.ok(Math.abs(s.x + s.width / 2 - 200) < 0.01 && Math.abs(s.y + s.height / 2 - 200) < 0.01); assert.equal(s.rotate, 12);
  const c = place('crown', f); assert.ok(c.y + c.height / 2 < f.y);
  for (const l of LENSES) { const p = place(l, { x: 0, y: 0, width: 100, height: 120 }); assert.ok(p.width > 0 && p.height > 0, l); }
});

import { fromDetector } from '../src/lib/faceLens';
test('the detector face maps to ours; a mirrored camera swaps the eyes so shades stay on the eyes on screen', () => {
  const d = { bounds: { x: 10, y: 20, width: 100, height: 120 }, rollAngle: 5, landmarks: { LEFT_EYE: { x: 80, y: 60 }, RIGHT_EYE: { x: 40, y: 60 } } };
  const f = fromDetector(d); assert.equal(f.roll, 5); assert.deepEqual(f.leftEye, { x: 80, y: 60 });
  assert.deepEqual(fromDetector(d, true).leftEye, { x: 40, y: 60 });
  assert.equal(fromDetector({ bounds: { x: 0, y: 0, width: 1, height: 1 } }).roll, 0);
});
