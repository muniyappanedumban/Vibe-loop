import test from 'node:test';
import assert from 'node:assert/strict';
import { greenScreenOn, KEYS, STRENGTHS } from '../src/lib/greenScreen';

test('green screen is strictly off unless the switch is exactly true', () => {
  for (const f of [undefined, null, {}, { greenScreen: 'true' }, { greenScreen: 1 }, { greenScreen: false }]) assert.equal(greenScreenOn(f), false);
  assert.equal(greenScreenOn({ greenScreen: true }), true);
});

test('the choices match what the server accepts', () => {
  assert.deepEqual([...KEYS], ['green', 'blue']);
  assert.ok(STRENGTHS.every(n => n >= 1 && n <= 10));
});
