import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pickTab, isSafe, SAFE_AFTER } from '../src/lib/recoveryRules';

test('a deep link wins over the remembered tab', () => assert.equal(pickTab('Explore', 'Feed', ['Feed', 'Explore'], true), 'Explore'));
test('the remembered tab opens only when recovery is ON and the tab is still on the bar', () => {
  assert.equal(pickTab(undefined, 'Feed', ['Feed', 'Explore'], true), 'Feed');
  assert.equal(pickTab(undefined, 'Feed', ['Feed', 'Explore'], false), undefined);
  assert.equal(pickTab(undefined, 'Gone', ['Feed', 'Explore'], true), undefined);
});
test('safe mode after SAFE_AFTER failed starts, never while OFF', () => {
  assert.equal(isSafe(SAFE_AFTER - 1, true), false); assert.equal(isSafe(SAFE_AFTER, true), true); assert.equal(isSafe(99, false), false);
});
