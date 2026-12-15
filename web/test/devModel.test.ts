import { test } from 'node:test';
import assert from 'node:assert/strict';
import { devOn, devSections, tryProblem } from '../src/devModel.ts';

test('the developer page is OFF unless bizApi is true', () => {
  assert.equal(devOn(undefined), false); assert.equal(devOn({ bizApi: 'yes' }), false); assert.equal(devOn({ bizApi: true }), true);
});
test('Try it shows only while the sandbox part is on', () => {
  assert.ok(!devSections({}).some(([id]) => id === 'dev-try'));
  assert.ok(devSections({ bizApiSandbox: true }).some(([id]) => id === 'dev-try'));
});
test('the playground refuses live keys and empty fields', () => {
  assert.match(tryProblem('lvb_live_abc', 'u1', 'hi')!, /test key/);
  assert.equal(tryProblem('', 'u1', 'hi'), 'Paste a key.');
  assert.equal(tryProblem('lvb_test_abc', ' ', 'hi'), 'Write the customer ID.');
  assert.equal(tryProblem('lvb_test_abc', 'u1', 'hi'), null);
});
