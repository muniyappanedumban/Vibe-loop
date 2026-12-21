import assert from 'node:assert/strict';
import { test } from 'node:test';
import { grams, missing, newKey, pinOk, weight } from '../src/shop/parcels';
const s = { name: 'Riya', phone: '90000 00001', address: '1 Lake Road', pin: '636701' };
test('a weight is read, and a wrong one is not', () => {
  assert.deepEqual(['800', '800 g', '1.5 kg', '1,5kg', '0', 'two kg', '900 kg', '11000 kg'].map(grams), [800, 800, 1500, 1500, null, null, 900_000, null]); assert.equal(weight(800), '800 g'); assert.equal(weight(1500), '1.5 kg');
});
test('the first missing thing is named', () => {
  const a = { from: s, to: s, what: 'Sweets', weight: '800' }; assert.equal(missing(a), null); assert.equal(missing({ ...a, from: { ...s, pin: '012345' } }), 'from'); assert.equal(missing({ ...a, to: { ...s, phone: '12' } }), 'to'); assert.equal(missing({ ...a, weight: 'x' }), 'weight'); assert.equal(missing({ ...a, what: ' ' }), 'what'); assert.ok(!pinOk('12345'));
});
test('a booking key fits the server', () => { for (let i = 0; i < 50; i++) assert.match(newKey(), /^[a-z0-9]{12,32}$/); });
