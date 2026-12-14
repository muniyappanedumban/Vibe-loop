import { test } from 'node:test';
import assert from 'node:assert/strict';
import { shouldNudge } from '../src/lib/faceCount.ts';

test('nudge only with faces and no one tagged', () => {
  assert.equal(shouldNudge(2, 'beach day'), true);
  assert.equal(shouldNudge(0, 'beach day'), false);
  assert.equal(shouldNudge(null, 'beach day'), false);
  assert.equal(shouldNudge(1, 'with @riya'), false);
});
