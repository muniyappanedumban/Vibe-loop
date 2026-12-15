import test from 'node:test';
import assert from 'node:assert/strict';
import { closedFor, limBody, limOf } from '../src/lib/blinkLimit';

test('a look limit is sent only with a photo or video and no chain', () => {
  assert.deepEqual(limBody({ views: 3, showSec: 5 }, true), { views: 3, showSec: 5 });
  assert.deepEqual(limBody({ views: 3, showSec: 5 }, false), {});
  assert.deepEqual(limBody(null, true), {});
});
test('a draft keeps its limit, and a wrong one is dropped', () => {
  assert.deepEqual(limOf({ views: 1, showSec: 10 }), { views: 1, showSec: 10 });
  assert.equal(limOf({ views: 2, showSec: 5 }), null); assert.equal(limOf(undefined), null);
});
test('closed for others until opened, never for its author', () => {
  assert.deepEqual(closedFor({ limit: { views: 3, sec: 5, left: 0 } }, false), { left: 0, sec: 5 });
  assert.equal(closedFor({ limit: { views: 3, sec: 5, left: 2 } }, true), null); assert.equal(closedFor({}, false), null);
});
