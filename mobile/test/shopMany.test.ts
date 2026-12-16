// Pictures for many products: only what the shop says, and never more than the admin and the free ones allow.
import test from 'node:test';
import assert from 'node:assert/strict';
import { many } from '../src/shop/manyRules';
const x = { id: 'p', name: 'Idli batter', price: 4500, unit: '1 kg', photo: '/media/a.png' };
test('how many at once', () => { assert.equal(many.room({ most: 12, left: 3 }), 3); assert.equal(many.room({ most: 12, left: null }), 12); assert.equal(many.room(null), 0); });
test('no price, no price on the picture', () => { assert.equal(many.words({ ...x, price: null }, { price: true, shop: '' }).price, ''); assert.equal(many.words(x, { price: false, shop: '' }).price, ''); assert.match(many.words(x, { price: true, shop: 'A' }).price, /45/); });
test('nothing is added', () => { assert.deepEqual(many.words({ ...x, unit: '' }, { price: false, shop: '' }), { title: 'Idli batter', facts: [], price: '', unit: '', shop: '' }); });
