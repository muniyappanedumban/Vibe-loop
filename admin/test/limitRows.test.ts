import { test } from 'node:test';
import assert from 'node:assert/strict';
import { limitRows } from '../src/limitRows.ts';

test('Preview Room: a limit that is a group gets a row per part (it crashed the page)', () => {
  assert.deepEqual(limitRows({ maxGroupSize: 50, write: { message: 30, post: [1, 2] }, platformFee: 0.1, none: null }),
    [['maxGroupSize', '50'], ['write · message', '30'], ['write · post', '[1,2]'], ['platformFee', '10.0%'], ['none', 'null']]);
});
