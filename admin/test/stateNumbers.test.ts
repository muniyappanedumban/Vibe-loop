import { test } from 'node:test'; import assert from 'node:assert/strict';
import { numbersProblem, MOST } from '../src/stateNumbers.ts';
test('only numbers the server takes can be saved, and an empty list is allowed', () => {
  assert.equal(numbersProblem([]), null); assert.equal(numbersProblem([{ n: '102', name: 'Ambulance' }]), null);
  for (const n of ['12', '+9144', '10 2', '123456789012', '']) assert.match(numbersProblem([{ n, name: 'Help' }])!, /digits/);
  assert.match(numbersProblem([{ n: '102', name: 'A' }])!, /who answers/); assert.match(numbersProblem([{ n: '102', name: 'Ambulance' }, { n: '102', name: 'Other' }])!, /twice/);
  assert.match(numbersProblem(Array.from({ length: MOST + 1 }, (_, i) => ({ n: String(100 + i), name: 'Help' })))!, /At most/);
});
