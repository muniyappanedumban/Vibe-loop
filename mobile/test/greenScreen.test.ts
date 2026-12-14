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

import { slowMagicOn, slowSpan } from '../src/lib/greenScreen';
test('slow magic: strict switch and the same span rules as the server', () => {
  assert.equal(slowMagicOn({ slowMagic: 'true' }), false); assert.equal(slowMagicOn({ slowMagic: true }), true);
  assert.deepEqual(slowSpan('1', '2,5'), { start: 1, end: 2.5 });
  for (const [a, b] of [['x', '2'], ['2', '2.1'], ['0', '11']]) assert.equal(typeof slowSpan(a, b), 'string');
});
