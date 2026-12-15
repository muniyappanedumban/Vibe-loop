import test from 'node:test'; import assert from 'node:assert/strict';
import { cleanGstin, gstinShape, isPause } from '../src/lib/planPause';
test('only the server’s own answer shows a pause', () => {
  assert.ok(isPause({ on: true, maxDays: 30, canPause: true, paused: null })); assert.ok(isPause({ on: true, maxDays: 30, canPause: false, paused: { planName: 'Plus', daysLeft: 9, until: null } }));
  for (const x of [null, {}, { on: true, maxDays: 30, canPause: true }, { on: true, maxDays: 30, canPause: true, paused: {} }]) assert.ok(!isPause(x));
});
test('a GSTIN as typed', () => { assert.equal(cleanGstin(' 33abcde 1234f1z5'), '33ABCDE1234F1Z5'); assert.ok(gstinShape('33ABCDE1234F1Z5')); assert.ok(!gstinShape('33ABCDE1234F1X5')); });
