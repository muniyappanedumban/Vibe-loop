import test from 'node:test';
import assert from 'node:assert/strict';
import { leaveNow, SPOTS, wayBody } from '../src/lib/arrive';

test('a way goes to the booking as whole minutes and no place', () => {
  assert.deepEqual(wayBody({ min: 24.2, km: 8.4 }, 'two'), { by: 'two', min: 25, km: 8.4 });
  assert.deepEqual(wayBody({ min: 0, km: 0 }, 'walk'), { by: 'walk', min: 1, km: 0 });
  assert.equal(wayBody({ min: 9000, km: 9000 }, 'car').min, 1440);
});
test('leave now when the hour has passed', () => { assert.equal(leaveNow(10, 10), true); assert.equal(leaveNow(11, 10), false); assert.deepEqual(SPOTS, ['entrance', 'parking', 'pickup']); });
