import test from 'node:test'; import assert from 'node:assert/strict';
import { plainError } from '../src/lib/plainError';
test('framework words become a plain sentence; real messages pass through', () => {
  assert.equal(plainError('Not Found'), "This isn't available right now.");
  assert.equal(plainError('Method Not Allowed'), "This can't be done here right now.");
  assert.equal(plainError('Not enabled'), "This isn't switched on right now.");
  assert.equal(plainError('Amount is above your limit'), 'Amount is above your limit');
});
