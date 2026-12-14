import test from 'node:test';
import assert from 'node:assert/strict';
import { BASE_TEMPLATES, loopTemplates } from '../src/lib/loopSeasonal';

test('festival template only while the switch is on and the admin festival theme is live', () => {
  assert.deepEqual(loopTemplates({}, { name: 'Pongal', endAt: Date.now() + 1e6 }), BASE_TEMPLATES);
  assert.deepEqual(loopTemplates({ loopSeasonal: true }, null), BASE_TEMPLATES);
  assert.equal(loopTemplates({ loopSeasonal: true }, { name: 'Pongal', endAt: Date.now() + 1e6 })[0], 'Pongal special');
  assert.deepEqual(loopTemplates({ loopSeasonal: true }, { name: 'Pongal', endAt: Date.now() - 1 }), BASE_TEMPLATES);
});
