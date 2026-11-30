import test from 'node:test';
import assert from 'node:assert/strict';
import { enabledVideoTypes, videoMaxSec, tooLong, fmtDur } from '../src/lib/videoTypes';
test('only admin-enabled types; missing list = server default without promotion and job', () => {
  assert.deepEqual(enabledVideoTypes(undefined).map(t => t.key), ['shorts', 'story', 'vlog', 'other']);
  assert.deepEqual(enabledVideoTypes(['vlog', 'job', 'bogus']).map(t => t.key), ['vlog', 'job']);
  assert.equal(enabledVideoTypes([]).length, 0);
});
test('per-type cap from limits, fallback, plain Drop uses postVideoMaxSec', () => {
  assert.equal(videoMaxSec(null, { vlogVideoMaxSec: 300 }, 45), 45);
  assert.equal(videoMaxSec('vlog', { vlogVideoMaxSec: 300 }, 45), 300);
  assert.equal(videoMaxSec('vlog', {}, 45), 600);
  assert.equal(videoMaxSec('job', { jobVideoMaxSec: 'x' }, 45), 120);
});
test('length check before upload, trim counts', () => {
  assert.equal(tooLong(70, 70, 60), true);
  assert.equal(tooLong(70, 55, 60), false);
  assert.equal(tooLong(60.4, undefined, 60), false);
});
test('friendly durations: seconds only under a minute', () => {
  assert.equal(fmtDur(45), '45s'); assert.equal(fmtDur(59.6), '1 min'); assert.equal(fmtDur(60), '1 min'); assert.equal(fmtDur(90), '1 min 30s');
  assert.equal(fmtDur(120), '2 min'); assert.equal(fmtDur(600), '10 min'); assert.equal(fmtDur(0), '0s'); assert.equal(fmtDur(-3), '0s'); assert.equal(fmtDur(NaN), '0s'); assert.equal(fmtDur(undefined as any), '0s');
});
