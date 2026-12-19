import test from 'node:test'; import assert from 'node:assert/strict';
import { cameraModesOn, DESTS, shotKind, routeFor } from '../src/lib/cameraModes';
test('camera modes: OFF unless the camera and its own switch are on; clip is video; live opens the live room', () => {
  assert.equal(cameraModesOn({}), false); assert.equal(cameraModesOn({ cameraModes: true }), false); assert.equal(cameraModesOn({ makeCamera: true, cameraModes: true }), true);
  assert.deepEqual(DESTS, ['post', 'story', 'clip', 'live']); assert.ok(!DESTS.join().includes('reel'));
  assert.equal(shotKind('clip', 'photo'), 'video'); assert.equal(shotKind('post', 'photo'), 'photo');
  assert.equal(routeFor('live').route, 'LiveRoom'); assert.equal((routeFor('story').params as any).params.mode, 'story');
});
