import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ALL_KEYS, NOT_APPLICABLE, enabledKeys, motionHeldBack } from '../src/motion/runtime.ts';
const allOn = { motion: { places: Object.fromEntries(ALL_KEYS.map(k => [k, true])) } };
test('R124: the person, data saver, 2g and low-end devices hold every motion back', () => {
  for (const env of [{ personalOff: true }, { saveData: true }, { effectiveType: '2g' }, { effectiveType: 'slow-2g' }, { cores: 2 }, { memoryGb: 1 }])
    assert.deepEqual(enabledKeys(allOn, env), [], JSON.stringify(env));
  assert.equal(motionHeldBack({ effectiveType: '4g', cores: 8, memoryGb: 8 }), false);
  assert.equal(enabledKeys(allOn, { effectiveType: '4g', cores: 8 }).length, ALL_KEYS.length - Object.keys(NOT_APPLICABLE).length);
});

test('the admin motion master OFF holds every motion back', () => {
  assert.deepEqual(enabledKeys({ motion: { master: false, places: allOn.motion.places } }, {}), []);
});
