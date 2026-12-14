import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ASSISTANT, assistantOf, isDefault } from '../src/lib/assistantLabel';

test('nothing from the server: the defaults', () => { assert.deepEqual(assistantOf(undefined), ASSISTANT); assert.deepEqual(assistantOf({ name: '', version: 7 }), ASSISTANT); });
test("the admin's words are used, odd ones are not", () => {
  const a = assistantOf({ name: 'RAJI', version: '1.1', line: 'Day and night', whatsNew: ['Reads your day', '<b>x</b>', 3, ''] });
  assert.equal(a.label, 'RAJI 1.1'); assert.deepEqual(a.whatsNew, ['Reads your day']); assert.equal(isDefault(a, 'name'), true); assert.equal(isDefault(a, 'line'), false);
  assert.equal(assistantOf({ name: '<script>' }).name, 'RAJI'); assert.equal(assistantOf({ name: 'x'.repeat(21) }).name, 'RAJI');
});
