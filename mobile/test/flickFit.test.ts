import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { flickFit, pinchScale, ZOOM_MAX } from '../src/lib/flickFit';
test('OFF: always fill (today)', () => { assert.equal(flickFit(false, { width: 1920, height: 1080 }, 'contain'), 'cover'); });
test('ON: portrait fills, landscape and square are shown whole, unknown size fills', () => {
  assert.equal(flickFit(true, { width: 1080, height: 1920 }, null), 'cover');
  assert.equal(flickFit(true, { width: 1920, height: 1080 }, null), 'contain');
  assert.equal(flickFit(true, { width: 1080, height: 1080 }, null), 'contain');
  assert.equal(flickFit(true, null, null), 'cover');
});
test('the person\'s own fit/fill choice wins', () => { assert.equal(flickFit(true, { width: 1080, height: 1920 }, 'contain'), 'contain'); assert.equal(flickFit(true, { width: 1920, height: 1080 }, 'cover'), 'cover'); });
test('pinch scale is held between 1x and the max', () => { assert.equal(pinchScale(100, 50), 1); assert.equal(pinchScale(100, 250), 2.5); assert.equal(pinchScale(100, 900), ZOOM_MAX); assert.equal(pinchScale(0, 100), 1); });
test('VideoClip uses it only for Flicks, behind features.flickFit, and pinch springs back to 1x', () => {
  const v = readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
  assert.match(v, /features as any\)\.flickFit === true\) && !!flick/); assert.match(v, /toValue: 1/); assert.match(v, /setChoice\(null\)/);
});
