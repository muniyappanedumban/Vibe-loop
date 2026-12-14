import test from 'node:test';
import assert from 'node:assert/strict';
import { allowedSecs, guide, makeCameraOn } from '../src/lib/makeCamera';

test('make camera: strict switch, crop guides fit the view, video length capped by the admin', () => {
  assert.equal(makeCameraOn({ makeCamera: 'true' }), false); assert.equal(makeCameraOn({ makeCamera: true }), true);
  const g = guide(400, 800, '1:1'); assert.deepEqual(g, { x: 0, y: 200, w: 400, h: 400 });
  const t = guide(400, 600, '9:16'); assert.ok(t.h <= 600 && Math.abs(t.w / t.h - 9 / 16) < 1e-9);
  assert.equal(allowedSecs(60, 30), 30); assert.equal(allowedSecs(15, undefined), 15);
});
