import { test } from 'node:test';
import assert from 'node:assert/strict';
import { filterStates } from '../src/lib/india';

test('empty search lists all 36 states and union territories', () => { assert.equal(filterStates('').length, 36); });
test('search by name or code', () => {
  assert.deepEqual(filterStates('tamil').map(x => x.code), ['TN']);
  assert.deepEqual(filterStates('ts').map(x => x.code), ['TS']);
  assert.equal(filterStates('zzz').length, 0);
});
