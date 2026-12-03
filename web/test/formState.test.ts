import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formState } from '../src/formState.ts';
const now = 1_800_000_000_000;
test('lead-form labels follow the server review states', () => {
  assert.equal(formState({ status: 'held' }, now).label, 'Waiting for review');
  const r = formState({ status: 'refused', refused: 'Asks for Aadhaar numbers' }, now); assert.equal(r.label, 'Not shown'); assert.match(r.why!, /Asks for Aadhaar/);
  assert.equal(formState({ status: 'closed' }, now).label, 'Closed');
  assert.equal(formState({ status: 'active', expiresAt: now - 1 }, now).label, 'Ended');
  assert.equal(formState({ status: 'active', targetCount: 10, responses: 10 }, now).label, 'Full');
  const l = formState({ status: 'active', targetCount: 10, responses: 3 }, now); assert.equal(l.label, 'Live'); assert.equal(l.live, true);
});
