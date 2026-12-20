import { test } from 'node:test'; import assert from 'node:assert/strict';
import { faultOf } from '../src/lib/mediaFault';
test('404/410 = gone, 401/403 = not allowed, the rest = connection', () => {
  assert.equal(faultOf(404), 'gone'); assert.equal(faultOf(410), 'gone'); assert.equal(faultOf(403), 'denied'); assert.equal(faultOf(401), 'denied');
  assert.equal(faultOf(null), 'net'); assert.equal(faultOf(500), 'net');
});
