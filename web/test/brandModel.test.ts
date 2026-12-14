import { test } from 'node:test';
import assert from 'node:assert/strict';
import { brandSwitchOn, savedBrand, saveBrand, current, byBrand, ALL } from '../src/brandModel.ts';

test('off unless exactly true', () => { assert.equal(brandSwitchOn({ 'adworks.brandSwitch': 1 }), false); assert.equal(brandSwitchOn({ 'adworks.brandSwitch': true }), true); });
test('the saved brand counts only while it is still an active brand', () => {
  const m = new Map<string, string>(); const st = { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) };
  saveBrand('br_1', st); assert.equal(savedBrand(st), 'br_1'); assert.equal(current('br_1', [{ id: 'br_1' }]), 'br_1'); assert.equal(current('br_1', [{ id: 'br_2' }]), ALL);
  saveBrand(ALL, st); assert.equal(savedBrand(st), ALL);
  assert.equal(savedBrand({ getItem: () => { throw new Error('blocked'); } }), ALL);      // storage blocked: all brands, no crash
});
test('the list keeps only that brand; all shows everything', () => {
  const cs = [{ id: 'a', creative: { brandId: 'br_1' } }, { id: 'b', creative: {} }, { id: 'c', creative: null }];
  assert.deepEqual(byBrand(cs, 'br_1').map(c => c.id), ['a']); assert.equal(byBrand(cs, ALL).length, 3);
});
