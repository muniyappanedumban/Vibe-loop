import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { isLowFrom, lowBatteryNow } from '../src/lib/lowBattery';
test('low at or under the admin percent, not while charging; power saver always counts', () => {
  assert.equal(isLowFrom(0.2, false, false, 20), true); assert.equal(isLowFrom(0.21, false, false, 20), false);
  assert.equal(isLowFrom(0.1, true, false, 20), false); assert.equal(isLowFrom(0.9, true, true, 20), true); assert.equal(isLowFrom(null, false, false, 20), false);
});
test('switch OFF = never low', () => { assert.equal(lowBatteryNow({ features: {} }), false); });
test('wired: autoplay waits and motion goes still', () => {
  assert.match(readFileSync(new URL('../src/lib/playerSwitches.ts', import.meta.url), 'utf8'), /low(?: \|\| weak)? \? \{ \.\.\.sw, autoplay: false \}/);
  assert.match(readFileSync(new URL('../src/lib/deviceClass.ts', import.meta.url), 'utf8'), /\|\| lowBatteryNow\(cfg\)/);
});

test("the person's own choice: auto follows the battery, on is always on, off never; only while the admin switch is on", async () => {
  const { lowWith, lowBatteryPrefOf } = await import('../src/lib/lowBattery.ts');
  assert.equal(lowWith(true, 'auto', true), true); assert.equal(lowWith(true, 'auto', false), false); assert.equal(lowWith(true, 'on', false), true);
  assert.equal(lowWith(true, 'off', true), false); assert.equal(lowWith(false, 'on', true), false);
  assert.equal(lowBatteryPrefOf(undefined), 'auto'); assert.equal(lowBatteryPrefOf('nonsense'), 'auto'); assert.equal(lowBatteryPrefOf('off'), 'off');
  const c = readFileSync('src/components/LowBattery.tsx', 'utf8'); assert.match(c, /if \(!feature\) return null/);
  assert.equal(readFileSync('App.tsx', 'utf8').split('<LowBatteryHost />').length - 1, 1);
});
